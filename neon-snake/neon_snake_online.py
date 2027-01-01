# -*- coding: utf-8 -*-
"""Онлайн-транспорт NEON SNAKE через публичные MQTT-брокеры.

Минимальный MQTT 3.1.1 поверх WebSocket на стандартной библиотеке:
CONNECT, SUBSCRIBE, PUBLISH QoS 0, PINGREQ и Last Will. Этого достаточно,
чтобы два игрока обменялись JSON-сообщениями через интернет по коду комнаты.
"""

import base64
import json
import os
import queue
import random
import socket
import ssl
import struct
import threading
import time

BROKERS = {
    "A": {"host": "broker.emqx.io", "port": 8084, "path": "/mqtt", "name": "EMQX"},
    "B": {"host": "broker.hivemq.com", "port": 8884, "path": "/mqtt", "name": "HiveMQ"},
}
TOPIC_ROOT = "neonsnake/v1/"
ROOM_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
KEEPALIVE = 30
CONNECT_TIMEOUT = 12.0


def room_code():
    """Первый символ выбирает брокер: A — EMQX, B — HiveMQ."""
    first = random.choice(("A", "B"))
    return first + "".join(random.choice(ROOM_ALPHABET) for _ in range(4))


def sanitize_room(value):
    # Только латиница и цифры: коды комнат ASCII (A/B + 4 символа).
    # Кириллица визуально похожа, но ломает MQTT-топик и совпадение кода.
    raw = str(value or "").upper()
    text = "".join(ch for ch in raw if ("A" <= ch <= "Z") or ("0" <= ch <= "9"))
    return text[:5]


def broker_for(code):
    key = str(code or "").strip().upper()[:1]
    return BROKERS.get(key, BROKERS["A"])


def broker_name(code):
    return broker_for(code)["name"]


def host_topic(code):
    return TOPIC_ROOT + str(code).upper() + "/h"


def guest_topic(code):
    return TOPIC_ROOT + str(code).upper() + "/g"


def _mqtt_str(text):
    data = str(text).encode("utf-8")
    return struct.pack(">H", len(data)) + data


def _mqtt_len(value):
    out = bytearray()
    rest = int(value)
    while True:
        byte = rest % 128
        rest //= 128
        if rest:
            byte |= 0x80
        out.append(byte)
        if not rest:
            return bytes(out)


def _mqtt_packet(header, body):
    return bytes((header,)) + _mqtt_len(len(body)) + body


class _WebSocket:
    """Клиент WebSocket с бинарными кадрами и маскированием."""

    def __init__(self, host, port, path):
        self.host = host
        self.port = port
        self.path = path
        self.sock = None
        self.buffer = b""
        self.send_lock = threading.Lock()
        self.closed = False

    def connect(self):
        raw = socket.create_connection((self.host, self.port), timeout=CONNECT_TIMEOUT)
        context = ssl.create_default_context()
        sock = context.wrap_socket(raw, server_hostname=self.host)
        self.sock = sock
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        request = (
            "GET %s HTTP/1.1\r\n"
            "Host: %s:%d\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\n"
            "Sec-WebSocket-Version: 13\r\n"
            "Sec-WebSocket-Protocol: mqtt\r\n"
            "Origin: https://platonovplaton250313-del.github.io\r\n"
            "User-Agent: NEON-SNAKE/1.3.1\r\n"
            "\r\n" % (self.path, self.host, self.port, key)
        )
        sock.sendall(request.encode("ascii"))
        deadline = time.monotonic() + CONNECT_TIMEOUT
        while b"\r\n\r\n" not in self.buffer:
            if time.monotonic() > deadline:
                raise OSError("websocket handshake timeout")
            chunk = sock.recv(4096)
            if not chunk:
                raise OSError("websocket closed during handshake")
            self.buffer += chunk
        head, self.buffer = self.buffer.split(b"\r\n\r\n", 1)
        lines = head.decode("latin1", "replace").split("\r\n")
        if not lines or " 101 " not in (" " + lines[0] + " "):
            raise OSError("websocket handshake failed: %s" % (lines[0] if lines else "?"))
        sock.settimeout(1.0)

    def recv_frame(self):
        """Возвращает (opcode, payload) или None при тайм-ауте.

        Заголовок не расходуется, пока в буфере нет всего кадра: иначе
        тайм-аут посреди payload сдвинул бы поток и клиент перестал бы
        принимать сообщения.
        """
        try:
            while True:
                if len(self.buffer) >= 2:
                    b1, b2 = self.buffer[0], self.buffer[1]
                    length = b2 & 0x7F
                    pos = 2
                    if length == 126:
                        if len(self.buffer) >= 4:
                            length = struct.unpack(">H", self.buffer[2:4])[0]
                            pos = 4
                        else:
                            length = None
                    elif length == 127:
                        if len(self.buffer) >= 10:
                            length = struct.unpack(">Q", self.buffer[2:10])[0]
                            pos = 10
                        else:
                            length = None
                    if length is not None:
                        if length > 4 * 1024 * 1024:
                            raise OSError("websocket frame too large")
                        mask_len = 4 if (b2 & 0x80) else 0
                        total = pos + mask_len + length
                        if len(self.buffer) >= total:
                            frame = self.buffer[:total]
                            self.buffer = self.buffer[total:]
                            payload = frame[pos + mask_len:]
                            if mask_len:
                                mask = frame[pos:pos + 4]
                                payload = bytes(byte ^ mask[i % 4]
                                                for i, byte in enumerate(payload))
                            return b1 & 0x0F, payload
                chunk = self.sock.recv(65536)
                if not chunk:
                    raise OSError("websocket closed")
                self.buffer += chunk
        except socket.timeout:
            return None

    def send_frame(self, payload, opcode=0x2):
        if self.closed:
            return False
        payload = bytes(payload)
        header = bytearray((0x80 | opcode,))
        size = len(payload)
        if size <= 125:
            header.append(0x80 | size)
        elif size <= 65535:
            header.append(0x80 | 126)
            header += struct.pack(">H", size)
        else:
            header.append(0x80 | 127)
            header += struct.pack(">Q", size)
        mask = os.urandom(4)
        header += mask
        body = bytearray(payload)
        for i in range(len(body)):
            body[i] ^= mask[i % 4]
        try:
            with self.send_lock:
                self.sock.sendall(bytes(header) + bytes(body))
            return True
        except OSError:
            return False

    def close(self):
        if self.closed:
            return
        self.closed = True
        sock, self.sock = self.sock, None
        if sock is None:
            return
        try:
            sock.close()
        except OSError:
            pass


class MqttWsClient:
    """Минимальный MQTT-клиент поверх WebSocket."""

    def __init__(self, broker, client_id, will_topic=None, will_payload=None):
        self.broker = broker
        self.client_id = client_id[:23]
        self.will_topic = will_topic
        self.will_payload = will_payload or ""
        self.connected = False
        self.closed_by_user = False
        self.on_connect = None
        self.on_message = None
        self.on_close = None
        self._ws = None
        self._thread = None
        self._stop = threading.Event()
        self._rx = b""
        self._subs = []
        self._packet_id = 0
        self._last_pong = 0.0
        self._last_ping = 0.0

    def connect(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _next_packet_id(self):
        self._packet_id = 1 if self._packet_id >= 65535 else self._packet_id + 1
        return self._packet_id

    def _send_packet(self, header, body):
        ws = self._ws
        if ws is None or not self.connected:
            return False
        return ws.send_frame(_mqtt_packet(header, body), 0x2)

    def _build_connect(self):
        flags = 0x02  # clean session
        payload = _mqtt_str(self.client_id)
        if self.will_topic:
            flags |= 0x04  # will flag, will QoS 0
            payload += _mqtt_str(self.will_topic) + _mqtt_str(self.will_payload)
        header = (_mqtt_str("MQTT") + bytes((4, flags,
                                             (KEEPALIVE >> 8) & 0xFF,
                                             KEEPALIVE & 0xFF)))
        return _mqtt_packet(0x10, header + payload)

    def _send_subscribe(self, topic):
        pid = self._next_packet_id()
        body = struct.pack(">H", pid) + _mqtt_str(topic) + b"\x00"
        return self._send_packet(0x82, body)

    def subscribe(self, topic):
        topic = str(topic)
        if topic not in self._subs:
            self._subs.append(topic)
        if self.connected:
            self._send_subscribe(topic)

    def publish(self, topic, message):
        if not self.connected:
            return False
        body = _mqtt_str(topic) + str(message).encode("utf-8")
        return self._send_packet(0x30, body)

    def _feed(self, chunk):
        if not chunk:
            return
        self._rx += chunk
        while len(self._rx) >= 2:
            multiplier = 1
            length = 0
            offset = 1
            byte = 0
            while True:
                if offset >= len(self._rx):
                    return
                byte = self._rx[offset]
                offset += 1
                length += (byte & 0x7F) * multiplier
                multiplier *= 128
                if multiplier > 128 ** 4:
                    self._rx = b""
                    return
                if not (byte & 0x80):
                    break
            total = offset + length
            if len(self._rx) < total:
                return
            packet = self._rx[:total]
            self._rx = self._rx[total:]
            self._handle(packet, offset, length)

    def _handle(self, packet, offset, length):
        if not length:
            return
        kind = packet[0] >> 4
        flags = packet[0] & 0x0F
        if kind == 2:  # CONNACK
            if offset + 1 >= len(packet):
                return
            if packet[offset + 1] != 0:
                self._stop.set()
                return
            self.connected = True
            self._last_pong = time.monotonic()
            for topic in list(self._subs):
                self._send_subscribe(topic)
            if self.on_connect:
                self.on_connect()
        elif kind == 3:  # PUBLISH
            if offset + 2 > len(packet):
                return
            topic_len = (packet[offset] << 8) | packet[offset + 1]
            topic_start = offset + 2
            topic_end = topic_start + topic_len
            if topic_end > len(packet):
                return
            topic = packet[topic_start:topic_end].decode("utf-8", "replace")
            qos = (flags >> 1) & 0x03
            start = topic_end
            if qos > 0:
                start += 2
            if start > len(packet):
                return
            text = packet[start:].decode("utf-8", "replace")
            if self.on_message:
                self.on_message(topic, text)
        elif kind == 13:  # PINGRESP
            self._last_pong = time.monotonic()

    def _run(self):
        ws = None
        try:
            broker = self.broker
            ws = _WebSocket(broker["host"], broker["port"], broker["path"])
            self._ws = ws
            ws.connect()
            ws.send_frame(self._build_connect(), 0x2)
            last_ping = time.monotonic()
            connect_deadline = time.monotonic() + CONNECT_TIMEOUT
            while not self._stop.is_set():
                now = time.monotonic()
                if not self.connected and now > connect_deadline:
                    raise OSError("connect timeout")
                if self.connected and now - last_ping >= KEEPALIVE / 2.0:
                    last_ping = now
                    ws.send_frame(b"\xc0\x00", 0x2)
                    self._last_ping = now
                if self.connected and self._last_pong and now - self._last_pong > KEEPALIVE * 2.5:
                    break
                frame = ws.recv_frame()
                if frame is None:
                    continue
                opcode, payload = frame
                if opcode == 0x8:  # close
                    break
                if opcode == 0x9:  # ping
                    ws.send_frame(payload, 0xA)
                    continue
                if opcode == 0xA:  # pong
                    self._last_pong = time.monotonic()
                    continue
                if opcode in (0x0, 0x1, 0x2):
                    # MQTT-парсер сам собирает пакет из нескольких кадров.
                    self._feed(payload)
        except (OSError, ssl.SSLError, ValueError) as exc:
            self._last_error = str(exc) or exc.__class__.__name__
        finally:
            self.connected = False
            if ws is not None:
                ws.close()
            self._ws = None
            self._rx = b""
            if not self.closed_by_user and self.on_close:
                reason = str(getattr(self, '_last_error', '') or 'lost')
                self.on_close(reason)

    def close(self, graceful=True):
        self.closed_by_user = True
        self._stop.set()
        if graceful and self.connected and self._ws is not None:
            self._ws.send_frame(b"\xe0\x00", 0x2)
        self.connected = False
        ws = self._ws
        if ws is not None:
            # Закрываем сокет, чтобы reader вышел из recv.
            try:
                if ws.sock is not None:
                    ws.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            ws.close()
        self.on_connect = None
        self.on_message = None
        self.on_close = None


class OnlineLink:
    """Ссылка для Game: очередь событий + JSON-сообщения, как у NetLink."""

    def __init__(self, role, code):
        self.role = role
        self.code = str(code).upper()
        self.events = queue.Queue()
        self.alive = True
        self.ready = False
        self.last_peer = time.monotonic()
        self.closed_by_user = False
        broker = broker_for(self.code)
        self.broker_name = broker["name"]
        own_topic = host_topic(self.code) if role == "host" else guest_topic(self.code)
        peer_topic = guest_topic(self.code) if role == "host" else host_topic(self.code)
        self.own_topic = own_topic
        self.peer_topic = peer_topic
        client_id = "neon-pc-%s-%04x" % ("h" if role == "host" else "g",
                                         random.randint(0, 0xFFFF))
        self.client = MqttWsClient(
            broker, client_id, will_topic=own_topic,
            will_payload=json.dumps({"t": "bye", "role": role}))
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_close = self._on_close
        # Резервный брокер: сначала по первому символу кода, затем другой.
        primary = broker_for(self.code)
        all_brokers = list(BROKERS.values())
        self.brokers = [primary] + [b for b in all_brokers if b is not primary]
        self.broker_index = 0

    def start(self):
        self._connect_broker(self.broker_index)

    def _connect_broker(self, index):
        if index >= len(self.brokers):
            self.events.put({"t": "closed", "reason": "все брокеры недоступны"})
            return
        self.broker_index = index
        self.broker = self.brokers[index]
        self.broker_name = self.broker["name"]
        client_id = "neon-pc-%s-%04x" % ("h" if self.role == "host" else "g",
                                         random.randint(0, 0xFFFF))
        self.client = MqttWsClient(
            self.broker, client_id, will_topic=self.own_topic,
            will_payload=json.dumps({"t": "bye", "role": self.role}))
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_close = self._on_close
        self.client.connect()

    def _on_connect(self):
        self.ready = True
        self.last_peer = time.monotonic()
        self.client.subscribe(self.peer_topic)
        self.events.put({"t": "ready", "broker": self.broker_name})

    def _on_message(self, topic, text):
        if topic != self.peer_topic:
            return
        if len(text) > 12000:
            return
        try:
            msg = json.loads(text)
        except (ValueError, TypeError):
            return
        if isinstance(msg, dict):
            self.last_peer = time.monotonic()
            self.events.put(msg)

    def _on_close(self, reason):
        was_ready = self.ready
        self.alive = False
        self.ready = False
        if not self.closed_by_user:
            if not was_ready and self.broker_index < len(self.brokers) - 1:
                next_index = self.broker_index + 1
                self.events.put({"t": "closed", "reason": "пробуем %s..." % self.brokers[next_index]["name"]})
                threading.Timer(1.0, lambda: self._connect_broker(next_index)).start()
                return
            self.events.put({"t": "closed", "reason": str(reason)})


    def send(self, msg):
        if not self.alive or not self.client.connected:
            return False
        try:
            return self.client.publish(
                self.own_topic,
                json.dumps(msg, separators=(",", ":"), ensure_ascii=False))
        except (TypeError, ValueError):
            return False

    def close(self):
        self.closed_by_user = True
        self.alive = False
        self.ready = False
        try:
            if self.client.connected:
                self.client.publish(
                    self.own_topic,
                    json.dumps({"t": "bye", "role": self.role},
                               separators=(",", ":")))
            self.client.close(graceful=True)
        except Exception:
            pass
