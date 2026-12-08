/*
 * YANDEX MUSIC PYTHON - Web Audio equalizer, spectrum and media bridge.
 *
 * The script is injected into every page of the embedded player. It connects
 * to the Python side through QWebChannel (object "ymBridge"), watches the
 * page's <audio>/<video> elements and exposes a small API as window.__ymEq.
 */
(function () {
    'use strict';

    if (window.__ymEq) {
        return;
    }

    var BANDS = [32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000];
    var BAR_COUNT = 30;
    var DEMO = location.hostname === 'ymusic.demo' ||
        (location.hostname === '127.0.0.1' && location.port !== '') ||
        !!window.__ymDemo;

    var state = {
        bridge: null,
        bridgeReady: false,
        ctx: null,
        filters: [],
        preamp: null,
        preampDb: 0,
        analyser: null,
        sourceMap: new WeakMap(),
        hookInFlight: new WeakSet(),
        hookedMedia: null,
        eqEnabled: false,
        gains: BANDS.map(function () { return 0; }),
        captureCtx: null,
        captureAnalyser: null,
        captureMedia: null,
        captureSrc: '',
        spectrumSource: 'sim',
        lastStatus: 'boot',
        lastError: '',
        pumping: false,
        lastPump: 0,
        flatFrames: 0, media: null,
        captured: [],
        lastMedia: null,
        sourceEdges: [],
        mediaSources: [],
        pumpError: '',
        mediaSeq: 0,
        hookedChain: null,
        chainList: [],
        suppressEdges: false
    };

    function log() {
        try {
            var args = Array.prototype.slice.call(arguments);
            console.log.apply(console, ['[YM]'].concat(args));
        } catch (e) { /* ignore */ }
    }

    function bridgeCall(name) {
        var bridge = state.bridge;
        if (!bridge || typeof bridge[name] !== 'function') {
            return;
        }
        try {
            bridge[name].apply(bridge, Array.prototype.slice.call(arguments, 1));
        } catch (e) {
            /* The page may be navigating; the next load reconnects. */
        }
    }

    function status(code, message) {
        state.lastStatus = code;
        state.lastError = message || '';
        bridgeCall('pushStatus', JSON.stringify({
            code: code,
            message: message || '',
            eqEnabled: state.eqEnabled,
            hooked: !!state.hookedMedia,
            source: state.spectrumSource,
            demo: DEMO
        }));
    }

    function deepMedia(root) {
        try {
            if (root && root.querySelectorAll) {
                return Array.prototype.slice.call(root.querySelectorAll('audio,video'));
            }
        } catch (e) { /* ignore inaccessible trees */ }
        return [];
    }

    function allMedia() {
        var media = deepMedia(document);
        var captured = state.captured || [];
        var out = [];
        var seen = [];
        for (var i = 0; i < media.length; i++) {
            if (seen.indexOf(media[i]) === -1) {
                seen.push(media[i]);
                out.push(media[i]);
            }
        }
        for (var j = 0; j < captured.length; j++) {
            if (seen.indexOf(captured[j]) === -1) {
                seen.push(captured[j]);
                out.push(captured[j]);
            }
        }
        return out;
    }

    function hasSource(media) {
        return !!(media && (media.currentSrc || media.src));
    }

    function mediaId(media) {
        if (!media) {
            return 0;
        }
        if (!media.__ymMediaId) {
            state.mediaSeq++;
            media.__ymMediaId = state.mediaSeq;
        }
        return media.__ymMediaId;
    }

    function isUiSound(media) {
        return !!media &&
            Number.isFinite(media.duration) &&
            media.duration > 0 &&
            media.duration < 0.75;
    }

    function activeMedia() {
        var all = allMedia().filter(hasSource);
        var media = all.filter(function (item) { return !isUiSound(item); });
        if (!media.length) {
            media = all;
        }
        for (var i = media.length - 1; i >= 0; i--) {
            if (!media[i].paused && !media[i].ended) {
                return media[i];
            }
        }
        if (state.lastMedia && hasSource(state.lastMedia) &&
            !state.lastMedia.ended && !isUiSound(state.lastMedia)) {
            return state.lastMedia;
        }
        return media[0] || null;
    }

    function rememberMedia(media, how) {
        if (!media) {
            return;
        }
        if (state.captured.indexOf(media) === -1) {
            state.captured.push(media);
            if (state.captured.length > 8) {
                state.captured.shift();
            }
        }
        if (how === 'play') {
            state.lastMedia = media;
        }
        try {
            watchMedia(media);
        } catch (e) { /* ignore */ }
        try {
            scheduleScan();
        } catch (e) { /* ignore */ }
    }

    function installMediaCapture() {
        if (window.__ymMediaCaptureInstalled) {
            return;
        }
        window.__ymMediaCaptureInstalled = true;

        // Yandex Music plays a detached <audio> element, so it never shows up
        // in document.querySelectorAll(). Capture it through the media API
        // itself, before the site starts playback.
        try {
            var proto = window.HTMLMediaElement && window.HTMLMediaElement.prototype;
            if (proto && typeof proto.play === 'function') {
                var originalPlay = proto.play;
                proto.play = function () {
                    try {
                        rememberMedia(this, 'play');
                    } catch (e) { /* ignore */ }
                    return originalPlay.apply(this, arguments);
                };
            }
        } catch (e) { /* ignore */ }

        try {
            var OriginalAudio = window.Audio;
            if (typeof OriginalAudio === 'function') {
                var YandexAudio = function (src) {
                    var element = arguments.length
                        ? new OriginalAudio(src)
                        : new OriginalAudio();
                    try {
                        rememberMedia(element, 'audio');
                    } catch (e) { /* ignore */ }
                    return element;
                };
                YandexAudio.prototype = OriginalAudio.prototype;
                window.Audio = YandexAudio;
            }
        } catch (e) { /* ignore */ }
    }

    function installGraphCapture() {
        if (window.__ymGraphCaptureInstalled) {
            return;
        }
        window.__ymGraphCaptureInstalled = true;

        // Yandex Music already routes its detached audio element through Web
        // Audio. A second createMediaElementSource() would throw, so remember
        // the site's own source -> target connections and insert our filters
        // into that existing graph instead.
        function rememberEdge(source, target) {
            try {
                if (state.suppressEdges) {
                    return;
                }
                state.sourceEdges.push({ from: source, to: target });
                if (state.sourceEdges.length > 60) {
                    state.sourceEdges.shift();
                }
            } catch (e) { /* ignore */ }
        }

        function patchConnect(node) {
            try {
                if (!node || node.__ymConnectPatched ||
                    typeof node.connect !== 'function') {
                    return;
                }
                var original = node.connect;
                node.connect = function (target) {
                    rememberEdge(node, target);
                    return original.apply(this, arguments);
                };
                node.__ymConnectPatched = true;
            } catch (e) { /* ignore */ }
        }

        try {
            var proto = window.AudioNode && window.AudioNode.prototype;
            if (proto && typeof proto.connect === 'function') {
                var originalConnect = proto.connect;
                proto.connect = function (target) {
                    try {
                        var isMediaSource = false;
                        if (window.MediaElementAudioSourceNode) {
                            isMediaSource = this instanceof window.MediaElementAudioSourceNode;
                        }
                        if (!isMediaSource && this && this.constructor) {
                            isMediaSource = this.constructor.name === 'MediaElementAudioSourceNode';
                        }
                        if (isMediaSource) {
                            rememberEdge(this, target);
                        }
                    } catch (e) { /* ignore */ }
                    return originalConnect.apply(this, arguments);
                };
            }
        } catch (e) { /* ignore */ }

        // Some browsers expose createMediaElementSource() on AudioContext
        // only, not on BaseAudioContext. Patch every prototype we can find and
        // record the created node together with its media element.
        try {
            var prototypes = [];
            var candidates = [
                window.BaseAudioContext && window.BaseAudioContext.prototype,
                window.AudioContext && window.AudioContext.prototype,
                window.webkitAudioContext && window.webkitAudioContext.prototype
            ];
            for (var i = 0; i < candidates.length; i++) {
                var candidate = candidates[i];
                if (candidate && prototypes.indexOf(candidate) === -1) {
                    prototypes.push(candidate);
                }
            }
            for (var j = 0; j < prototypes.length; j++) {
                var contextProto = prototypes[j];
                if (!contextProto || contextProto.__ymSourceFactoryPatched ||
                    typeof contextProto.createMediaElementSource !== 'function') {
                    continue;
                }
                (function (targetProto) {
                    var originalCreate = targetProto.createMediaElementSource;
                    targetProto.createMediaElementSource = function (media) {
                        var source = originalCreate.apply(this, arguments);
                        try {
                            state.mediaSources.push({
                                source: source,
                                media: media,
                                context: this
                            });
                            if (state.mediaSources.length > 12) {
                                state.mediaSources.shift();
                            }
                            patchConnect(source);
                        } catch (e) { /* ignore */ }
                        return source;
                    };
                    targetProto.__ymSourceFactoryPatched = true;
                })(contextProto);
            }
        } catch (e) { /* ignore */ }
    }

    function installAdCleanup() {
        if (window.__ymAdCleanupInstalled || location.hash === '#noads') {
            return;
        }
        window.__ymAdCleanupInstalled = true;

        // Yandex Music shows Plus paywalls, promo sections and adfox slots to
        // listeners without a subscription. Hide the visual noise; playback
        // itself (including previews) keeps working as usual.
        var adsCss = [
            '[class*="PaywallModal_root"]{display:none!important;}',
            '[class*="PlusSectionDesktop_content"],' +
                '[class*="PlusSectionDesktop_card"]{display:none!important;}',
            '[class*="SideAdvertBanner_root"],' +
                '[class*="TopAdvertBanner"],' +
                '[class*="AdvertBanner_root"],' +
                '[id^="adfox_"]{display:none!important;}',
            'iframe[src*="adfox"],' +
                'iframe[src*="an.yandex"],' +
                'iframe[src*="ads.yandex"]{display:none!important;}'
        ].join('\n');

        var lastCloseAttempt = 0;

        function ensureStyle() {
            var root = document.head || document.documentElement;
            if (!root) {
                return;
            }
            var style = document.getElementById('__ym_ad_cleanup');
            if (!style) {
                style = document.createElement('style');
                style.id = '__ym_ad_cleanup';
                root.appendChild(style);
            }
            if (style.textContent !== adsCss) {
                style.textContent = adsCss;
            }
        }

        function closePaywall() {
            try {
                var button = document.querySelector(
                    '[class*="PaywallModal_closeButton"]'
                );
                if (!button) {
                    return;
                }
                var now = Date.now();
                if (now - lastCloseAttempt < 1500) {
                    return;
                }
                lastCloseAttempt = now;
                button.click();
            } catch (e) { /* ignore */ }
        }

        function cleanupNow() {
            ensureStyle();
            closePaywall();
        }

        cleanupNow();

        // The paywall can be inserted long after the first paint (slow network,
        // SPA navigation), so watch the DOM instead of using a short timer.
        var scheduled = false;
        function scheduleCleanup() {
            if (scheduled) {
                return;
            }
            scheduled = true;
            setTimeout(function () {
                scheduled = false;
                cleanupNow();
            }, 200);
        }

        if (document.documentElement) {
            try {
                new MutationObserver(scheduleCleanup).observe(
                    document.documentElement,
                    { childList: true, subtree: true }
                );
            } catch (e) { /* ignore */ }
        }

        // Fallback for engines without MutationObserver.
        var attempts = 0;
        var timer = setInterval(function () {
            cleanupNow();
            attempts++;
            if (attempts >= 120) {
                clearInterval(timer);
            }
        }, 1000);
    }

    function metadata() {
        var md = navigator.mediaSession && navigator.mediaSession.metadata;
        if (!md) {
            return { title: '', artist: '', album: '', artwork: '' };
        }
        var art = '';
        if (md.artwork && md.artwork.length) {
            var best = null;
            var bestSize = -1;
            for (var i = 0; i < md.artwork.length; i++) {
                var item = md.artwork[i];
                var size = 0;
                if (item.sizes) {
                    size = parseInt(String(item.sizes).split('x')[0], 10) || 0;
                }
                if (size > bestSize) {
                    bestSize = size;
                    best = item;
                }
            }
            if (best && best.src) {
                art = best.src;
            }
        }
        return {
            title: md.title || '',
            artist: md.artist || '',
            album: md.album || '',
            artwork: art
        };
    }

    function mediaState() {
        var media = activeMedia();
        var md = metadata();
        var position = 0;
        var duration = 0;
        var playing = false;
        if (media) {
            playing = !media.paused && !media.ended;
            position = Number.isFinite(media.currentTime) ? media.currentTime : 0;
            duration = Number.isFinite(media.duration) && media.duration > 0 ? media.duration : 0;
        }
        return {
            hasMedia: !!media,
            playing: playing,
            position: position,
            duration: duration,
            mediaId: mediaId(media),
            hookedId: mediaId(state.hookedMedia),
            title: md.title,
            artist: md.artist,
            album: md.album,
            artwork: md.artwork,
            eqEnabled: state.eqEnabled,
            eqHooked: !!(media && state.sourceMap.has(media)),
            eqStatus: state.lastStatus,
            eqError: state.lastError,
            spectrumSource: state.spectrumSource,
            crossOrigin: media ? (media.crossOrigin || '') : '',
            demo: DEMO,
            page: location.href,
            ready: true
        };
    }

    function sendState() {
        state.media = activeMedia();
        bridgeCall('pushState', JSON.stringify(mediaState()));
    }

    function buildEqChain(ctx, destinations) {
        var outputs = Array.isArray(destinations) ? destinations.slice() : [destinations];
        var preamp = ctx.createGain();
        preamp.gain.value = 1;
        var filters = BANDS.map(function (frequency) {
            var filter = ctx.createBiquadFilter();
            filter.type = 'peaking';
            filter.frequency.value = frequency;
            filter.Q.value = 1.05;
            filter.gain.value = 0;
            return filter;
        });
        preamp.connect(filters[0]);
        for (var i = 0; i < filters.length - 1; i++) {
            filters[i].connect(filters[i + 1]);
        }
        var analyser = ctx.createAnalyser();
        analyser.fftSize = 512;
        analyser.smoothingTimeConstant = 0.8;
        analyser.minDecibels = -90;
        analyser.maxDecibels = -16;
        filters[filters.length - 1].connect(analyser);
        for (var d = 0; d < outputs.length; d++) {
            if (outputs[d]) {
                analyser.connect(outputs[d]);
            }
        }

        state.ctx = ctx;
        state.filters = filters;
        state.preamp = preamp;
        state.analyser = analyser;
        applyGains();
        return { preamp: preamp, filters: filters, analyser: analyser };
    }

    function rememberChain(media, ctx, chain) {
        for (var i = state.chainList.length - 1; i >= 0; i--) {
            if (state.chainList[i].media === media) {
                state.chainList.splice(i, 1);
            }
        }
        state.chainList.push({
            media: media,
            ctx: ctx,
            preamp: chain.preamp,
            filters: chain.filters,
            analyser: chain.analyser
        });
        if (state.chainList.length > 4) {
            state.chainList.shift();
        }
        applyGains();
    }

    function chainFor(media) {
        for (var i = state.chainList.length - 1; i >= 0; i--) {
            if (state.chainList[i].media === media) {
                return state.chainList[i];
            }
        }
        return null;
    }

    function ensureEqGraph() {
        if (state.ctx) {
            return;
        }
        var Ctx = window.AudioContext || window.webkitAudioContext;
        if (!Ctx) {
            throw new Error('Web Audio API недоступен');
        }
        var ctx = new Ctx();
        state.hookedChain = buildEqChain(ctx, ctx.destination);
    }

    function hookExistingGraph(media) {
        var edges = state.sourceEdges || [];
        var candidates = [];
        for (var i = 0; i < edges.length; i++) {
            var edge = edges[i];
            if (!edge || !edge.from || !edge.to) {
                continue;
            }
            var belongs = false;
            try {
                belongs = edge.from.mediaElement === media;
            } catch (e) { /* ignore */ }
            if (!belongs) {
                for (var m = 0; m < state.mediaSources.length; m++) {
                    if (state.mediaSources[m].source === edge.from &&
                        state.mediaSources[m].media === media) {
                        belongs = true;
                        break;
                    }
                }
            }
            if (belongs) {
                candidates.push(edge);
            }
        }
        if (!candidates.length) {
            return false;
        }
        var source = candidates[0].from;
        var targets = [];
        for (var t = 0; t < candidates.length; t++) {
            if (targets.indexOf(candidates[t].to) === -1) {
                targets.push(candidates[t].to);
            }
        }
        var ctx = source.context;
        if (!ctx || !targets.length) {
            return false;
        }
        var disconnected = 0;
        for (var d = 0; d < targets.length; d++) {
            try {
                source.disconnect(targets[d]);
                disconnected++;
            } catch (e) { /* target was already disconnected */ }
        }
        if (!disconnected) {
            return false;
        }
        var chain;
        try {
            chain = buildEqChain(ctx, targets);
        } catch (e) {
            for (var r = 0; r < targets.length; r++) {
                try { source.connect(targets[r]); } catch (e2) { /* ignore */ }
            }
            return false;
        }
        try {
            state.suppressEdges = true;
            source.connect(chain.preamp);
        } catch (e) {
            for (var r2 = 0; r2 < targets.length; r2++) {
                try { source.connect(targets[r2]); } catch (e2) { /* ignore */ }
            }
            return false;
        } finally {
            state.suppressEdges = false;
        }
        state.sourceMap.set(media, source);
        state.hookedMedia = media;
        state.hookedChain = chain;
        rememberChain(media, ctx, chain);
        media.__ymHookAttempts = 0;
        state.graphInfo = {
            candidates: candidates.length,
            targets: targets.map(function (item) {
                return item.constructor ? item.constructor.name : '?';
            }),
            chosen: targets[0].constructor ? targets[0].constructor.name : '?',
            context: ctx.state,
            sampleRate: ctx.sampleRate,
            mediaSources: state.mediaSources.length,
            edges: state.sourceEdges.length
        };
        resumeContexts();
        status('hooked', '');
        return true;
    }

    function dbToGain(db) {
        return Math.pow(10, (Number(db) || 0) / 20);
    }

    function applyGains() {
        var chains = state.chainList.length
            ? state.chainList
            : [{ ctx: state.ctx, preamp: state.preamp, filters: state.filters }];
        for (var c = 0; c < chains.length; c++) {
            var chain = chains[c];
            if (!chain.ctx || !chain.filters || !chain.filters.length) {
                continue;
            }
            var now = chain.ctx.currentTime;
            for (var i = 0; i < chain.filters.length; i++) {
                var gain = state.eqEnabled ? state.gains[i] || 0 : 0;
                try {
                    chain.filters[i].gain.setTargetAtTime(gain, now, 0.035);
                } catch (e) {
                    chain.filters[i].gain.value = gain;
                }
            }
            if (chain.preamp) {
                var preamp = state.eqEnabled ? dbToGain(state.preampDb) : 1;
                try {
                    chain.preamp.gain.setTargetAtTime(preamp, now, 0.035);
                } catch (e) {
                    chain.preamp.gain.value = preamp;
                }
            }
        }
    }

    function resumeContexts() {
        if (state.ctx && state.ctx.state === 'suspended') {
            state.ctx.resume().catch(function () {});
        }
        if (state.captureCtx && state.captureCtx.state === 'suspended') {
            state.captureCtx.resume().catch(function () {});
        }
    }

    function isSameOriginSource(src) {
        if (!src) {
            return true;
        }
        return src.indexOf('blob:') === 0 ||
            src.indexOf('data:') === 0 ||
            src.indexOf(location.origin + '/') === 0 ||
            src === location.origin;
    }

    function probeCors(src) {
        if (!src || isSameOriginSource(src)) {
            return Promise.resolve(true);
        }
        return fetch(src, {
            mode: 'cors',
            credentials: 'omit',
            headers: { Range: 'bytes=0-1' },
            cache: 'no-store'
        }).then(function (response) {
            return response.ok || response.status === 206;
        }).catch(function () {
            return false;
        });
    }

    function hookMedia(media) {
        if (state.sourceMap.has(media)) {
            resumeContexts();
            return Promise.resolve(true);
        }
        if (state.hookInFlight.has(media)) {
            return Promise.resolve(false);
        }
        state.hookInFlight.add(media);

        function release(result, retry) {
            state.hookInFlight.delete(media);
            if (result || retry) {
                media.__ymHookFailed = false;
            } else {
                media.__ymHookFailed = true;
            }
            return result;
        }

        if (hookExistingGraph(media)) {
            return Promise.resolve(release(true));
        }
        if (media.crossOrigin && (media.__ymHookAttempts || 0) < 6) {
            media.__ymHookAttempts = (media.__ymHookAttempts || 0) + 1;
            status('hooking', 'Подключаем эквалайзер…');
            setTimeout(function () {
                media.__ymHookFailed = false;
                if (state.eqEnabled) {
                    hookMedia(media).catch(function () {});
                }
            }, 450);
            return Promise.resolve(release(false, true));
        }
        try {
            ensureEqGraph();
        } catch (error) {
            status('error', 'Не удалось создать эквалайзер: ' + error.message);
            return Promise.resolve(release(false));
        }

        var src = media.currentSrc || media.src || '';
        var cross = !isSameOriginSource(src);
        if (cross && !media.crossOrigin) {
            // Routing a cross-origin element without CORS produces silence.
            // The user can opt into a one-time track restart with CORS.
            status('needs-restart', 'Нужно перезапустить трек с доступом к звуку');
            return Promise.resolve(release(false));
        }
        var precheck = (cross && media.crossOrigin)
            ? probeCors(src)
            : Promise.resolve(true);

        return precheck.then(function (allowed) {
            if (!allowed) {
                status('blocked', 'Источник не разрешает обработку звука');
                return false;
            }
            try {
                var source = state.ctx.createMediaElementSource(media);
                state.suppressEdges = true;
                try {
                    source.connect(state.preamp || state.filters[0]);
                } finally {
                    state.suppressEdges = false;
                }
                state.sourceMap.set(media, source);
                state.hookedMedia = media;
                var chain = state.hookedChain || {
                    preamp: state.preamp,
                    filters: state.filters,
                    analyser: state.analyser
                };
                rememberChain(media, state.ctx, chain);
                resumeContexts();
                applyGains();
                status('hooked', '');
                return true;
            } catch (error) {
                status('error', 'Не удалось подключить звук: ' + error.message);
                return false;
            }
        }).then(release, function (error) {
            status('error', 'Не удалось подключить звук: ' + (error && error.message ? error.message : error));
            return release(false);
        });
    }

    function restartForEq() {
        var media = activeMedia();
        if (!media) {
            status('no-media', 'Включите трек');
            return Promise.resolve(false);
        }
        var src = media.currentSrc || media.src || '';
        if (!src) {
            status('error', 'У трека нет источника звука');
            return Promise.resolve(false);
        }
        var position = Number.isFinite(media.currentTime) ? media.currentTime : 0;
        var wasPlaying = !media.paused;

        return probeCors(src).then(function (allowed) {
            if (!allowed) {
                status('blocked', 'Источник не разрешает обработку звука');
                return false;
            }
            return new Promise(function (resolve) {
                var settled = false;
                var timeout = setTimeout(function () {
                    finish(false, 'Тайм-аут загрузки трека');
                }, 15000);

                function finish(ok, message) {
                    if (settled) {
                        return;
                    }
                    settled = true;
                    clearTimeout(timeout);
                    if (ok) {
                        ensureEqGraph();
                        hookMedia(media).then(function () {
                            try {
                                media.currentTime = position;
                            } catch (e) { /* ignore */ }
                            if (wasPlaying) {
                                media.play().catch(function () {});
                            }
                            status('hooked', '');
                            sendState();
                            resolve(true);
                        });
                    } else {
                        status('error', message || 'Не удалось перезапустить трек');
                        try {
                            media.removeAttribute('crossorigin');
                            media.src = src;
                            media.load();
                            media.currentTime = position;
                            if (wasPlaying) {
                                media.play().catch(function () {});
                            }
                        } catch (e) { /* ignore */ }
                        resolve(false);
                    }
                }

                media.addEventListener('loadedmetadata', function () {
                    finish(true, '');
                }, { once: true });
                media.addEventListener('canplay', function () {
                    finish(true, '');
                }, { once: true });
                media.addEventListener('error', function () {
                    finish(false, 'Ошибка загрузки звука');
                }, { once: true });
                try {
                    media.crossOrigin = 'anonymous';
                    media.src = src;
                    media.load();
                } catch (error) {
                    finish(false, 'Ошибка: ' + error.message);
                }
            });
        });
    }

    function ensureCapture(media) {
        if (!media) {
            return;
        }
        var src = media.currentSrc || media.src || '';
        if (state.captureMedia === media && state.captureSrc === src) {
            return;
        }
        try {
            if (state.captureCtx) {
                state.captureCtx.close().catch(function () {});
            }
            state.captureCtx = null;
            state.captureAnalyser = null;
            state.captureMedia = null;
            state.captureSrc = '';

            if (typeof media.captureStream !== 'function') {
                state.spectrumSource = 'sim';
                return;
            }
            var stream = media.captureStream();
            if (!stream || !stream.getAudioTracks().length) {
                state.spectrumSource = 'sim';
                return;
            }
            var Ctx = window.AudioContext || window.webkitAudioContext;
            var ctx = new Ctx();
            var source = ctx.createMediaStreamSource(stream);
            var analyser = ctx.createAnalyser();
            analyser.fftSize = 512;
            analyser.smoothingTimeConstant = 0.8;
            analyser.minDecibels = -90;
            analyser.maxDecibels = -16;
            source.connect(analyser); // never connect to destination
            state.captureCtx = ctx;
            state.captureAnalyser = analyser;
            state.captureMedia = media;
            state.captureSrc = src;
            state.spectrumSource = 'capture';
            resumeContexts();
        } catch (error) {
            state.spectrumSource = 'sim';
        }
    }

    function barsFromAnalyser(analyser) {
        if (!analyser) {
            return null;
        }
        var data = new Uint8Array(analyser.frequencyBinCount);
        analyser.getByteFrequencyData(data);
        var sampleRate = analyser.context && analyser.context.sampleRate
            ? analyser.context.sampleRate
            : 48000;
        var nyquist = sampleRate / 2;
        var raw = new Array(BAR_COUNT);
        var peak = 0;
        for (var i = 0; i < BAR_COUNT; i++) {
            var f0 = 30 * Math.pow(16000 / 30, i / BAR_COUNT);
            var f1 = 30 * Math.pow(16000 / 30, (i + 1) / BAR_COUNT);
            var b0 = Math.max(0, Math.floor(f0 / nyquist * data.length));
            var b1 = Math.max(b0 + 1, Math.ceil(f1 / nyquist * data.length));
            var sum = 0;
            var count = 0;
            for (var j = b0; j < Math.min(b1, data.length); j++) {
                sum += data[j];
                count++;
            }
            var value = count ? (sum / count) / 255 : 0;
            raw[i] = Math.pow(value, 1.28);
            if (raw[i] > peak) {
                peak = raw[i];
            }
        }
        // Gentle auto-gain keeps the drawing lively on quiet and loud tracks
        // without letting every band pin to the ceiling.
        var norm = peak > 0.015 ? Math.min(1.8, 0.9 / peak) : 1;
        var bars = new Array(BAR_COUNT);
        for (var k = 0; k < BAR_COUNT; k++) {
            bars[k] = Math.min(1, raw[k] * norm);
        }
        return { bars: bars, peak: peak };
    }

    function simulate() {
        var t = performance.now() / 1000;
        var playing = false;
        var media = state.media || activeMedia();
        if (media) {
            playing = !media.paused && !media.ended;
        }
        var bars = new Array(BAR_COUNT);
        var level = playing ? 1 : 0.22;
        for (var i = 0; i < BAR_COUNT; i++) {
            var wave = 0.5 + 0.5 * Math.sin(t * (1.1 + i * 0.035) + i * 0.7);
            var pulse = 0.5 + 0.5 * Math.sin(t * 2.2 + i * 0.14);
            var value = (0.08 + 0.44 * wave * (0.55 + 0.45 * pulse)) * level;
            bars[i] = Math.max(0.015, Math.min(0.85, value));
        }
        return bars;
    }

    function pump(now) {
        if (!state.pumping) {
            return;
        }
        try {
            var media = activeMedia();
            if (media) {
                state.media = media;
                if (media !== state.captureMedia ||
                    (media.currentSrc || '') !== state.captureSrc) {
                    ensureCapture(media);
                }
                if (!media.paused) {
                    resumeContexts();
                }
            }

            if (!now) {
                now = performance.now();
            }
            if (now - state.lastPump >= 48) {
                state.lastPump = now;
                var result = null;
                var activeChain = media ? chainFor(media) : null;
                if (activeChain) {
                    state.ctx = activeChain.ctx;
                    state.filters = activeChain.filters;
                    state.preamp = activeChain.preamp;
                    state.analyser = activeChain.analyser;
                }
                if (state.eqEnabled && media && state.sourceMap.has(media) &&
                    state.analyser) {
                    result = barsFromAnalyser(state.analyser);
                    if (result) {
                        state.spectrumSource = 'eq';
                    }
                }
                if (!result && state.captureAnalyser) {
                    result = barsFromAnalyser(state.captureAnalyser);
                    if (result && result.peak > 0.004) {
                        state.spectrumSource = 'capture';
                    }
                }
                var bars = result ? result.bars : null;
                if (result && result.peak < 0.004 && media && !media.paused) {
                    state.flatFrames++;
                    if (state.flatFrames > 25) {
                        bars = simulate();
                        state.spectrumSource = 'sim';
                    }
                } else {
                    state.flatFrames = 0;
                }
                if (!bars) {
                    bars = simulate();
                    state.spectrumSource = 'sim';
                }
                bridgeCall('pushSpectrum', JSON.stringify(bars));
            }
            state.pumpError = '';
        } catch (error) {
            state.pumpError = String(error && error.message ? error.message : error);
        }
        requestAnimationFrame(pump);
    }

    function watchMedia(media) {
        if (!media || media.__ymWatched) {
            return;
        }
        media.__ymWatched = true;
        ['play', 'pause', 'ended', 'loadedmetadata', 'durationchange', 'volumechange', 'emptied']
            .forEach(function (eventName) {
                media.addEventListener(eventName, function () {
                    if (eventName === 'play' || eventName === 'loadedmetadata') {
                        resumeContexts();
                        ensureCapture(media);
                        if (eventName === 'play') {
                            media.__ymHookFailed = false;
                        }
                        if (state.eqEnabled &&
                            !state.sourceMap.has(media) &&
                            !media.__ymHookFailed) {
                            hookMedia(media).catch(function () {});
                        }
                    }
                    sendState();
                });
            });
    }

    function scan() {
        var media = allMedia();
        for (var i = 0; i < media.length; i++) {
            watchMedia(media[i]);
        }
        var current = activeMedia();
        if (current) {
            ensureCapture(current);
            if (state.sourceMap.has(current)) {
                state.hookedMedia = current;
            } else if (state.hookedMedia !== current) {
                state.hookedMedia = null;
            }
            if (state.eqEnabled &&
                !current.paused &&
                !state.sourceMap.has(current) &&
                !current.__ymHookFailed &&
                !state.hookInFlight.has(current)) {
                hookMedia(current).catch(function () {});
            }
        }
        if (current !== state.media) {
            state.media = current;
            sendState();
        }
    }

    function clickByLabel(labels) {
        for (var l = 0; l < labels.length; l++) {
            var buttons = document.querySelectorAll('button');
            for (var i = 0; i < buttons.length; i++) {
                var button = buttons[i];
                var label = button.getAttribute('aria-label') || button.title || '';
                if (label.indexOf(labels[l]) !== -1 && button.offsetParent !== null) {
                    try {
                        button.click();
                        return true;
                    } catch (e) { /* ignore */ }
                }
            }
        }
        return false;
    }

    function setEnabled(enabled) {
        state.eqEnabled = !!enabled;
        applyGains();
        if (!state.eqEnabled) {
            status('off', '');
            sendState();
            return Promise.resolve(true);
        }
        var media = activeMedia();
        if (!media) {
            status('no-media', 'Включите трек');
            sendState();
            return Promise.resolve(false);
        }
        if (state.sourceMap.has(media)) {
            resumeContexts();
            status('hooked', '');
            sendState();
            return Promise.resolve(true);
        }
        return hookMedia(media).then(function (ok) {
            if (!ok && state.lastStatus !== 'blocked' &&
                state.lastStatus !== 'error' &&
                state.lastStatus !== 'hooking') {
                status('needs-restart', 'Нужно перезапустить трек с доступом к звуку');
            }
            sendState();
            return ok;
        });
    }

    window.__ymEq = {
        setEnabled: setEnabled,
        setBand: function (index, gain) {
            if (index < 0 || index >= state.gains.length) {
                return;
            }
            state.gains[index] = Number(gain) || 0;
            applyGains();
        },
        setGains: function (gains) {
            if (Array.isArray(gains)) {
                for (var i = 0; i < state.gains.length; i++) {
                    state.gains[i] = Number(gains[i]) || 0;
                }
                applyGains();
            }
        },
        getGains: function () {
            return state.gains.slice();
        },
        setPreamp: function (db) {
            var value = Number(db) || 0;
            state.preampDb = Math.max(-12, Math.min(12, value));
            applyGains();
        },
        getPreamp: function () {
            return state.preampDb;
        },
        restart: restartForEq,
        prevTrack: function () {
            return clickByLabel(['Предыдущая песня', 'Предыдущий трек', 'Previous track']);
        },
        nextTrack: function () {
            return clickByLabel(['Следующая песня', 'Следующий трек', 'Next track']);
        },
        reconnect: function () {
            state.hookedMedia = null;
            scan();
            if (state.eqEnabled) {
                return setEnabled(true);
            }
            sendState();
            return Promise.resolve(true);
        },
        playPause: function () {
            var media = activeMedia();
            if (!media) {
                return Promise.resolve(false);
            }
            if (media.paused) {
                return media.play().then(function () {
                    sendState();
                    return true;
                }).catch(function () {
                    return false;
                });
            }
            media.pause();
            sendState();
            return Promise.resolve(true);
        },
        seek: function (seconds) {
            var media = activeMedia();
            if (!media) {
                return false;
            }
            var duration = Number.isFinite(media.duration) ? media.duration : 0;
            var target = Math.max(0, Number(seconds) || 0);
            if (duration > 0) {
                target = Math.min(duration, target);
            }
            try {
                media.currentTime = target;
                sendState();
                return true;
            } catch (e) {
                return false;
            }
        },
        setVolume: function (value) {
            var media = activeMedia();
            if (media) {
                media.volume = Math.max(0, Math.min(1, Number(value) || 0));
            }
        },
        refresh: function () {
            scan();
            sendState();
        },
        state: function () {
            return mediaState();
        },
        graph: function () {
            var info = state.graphInfo ? JSON.parse(JSON.stringify(state.graphInfo)) : {};
            info.pumpError = state.pumpError;
            info.mediaSources = state.mediaSources.length;
            info.edges = state.sourceEdges.length;
            return info;
        },
        debug: function () {
            var current = activeMedia();
            return {
                current: mediaId(current),
                hooked: mediaId(state.hookedMedia),
                captured: state.captured.map(mediaId),
                sources: state.mediaSources.map(function (item) {
                    return {
                        media: mediaId(item.media),
                        context: item.context ? item.context.state : '?'
                    };
                }),
                edges: state.sourceEdges.map(function (edge) {
                    var id = 0;
                    try {
                        id = mediaId(edge.from.mediaElement);
                    } catch (e) { /* ignore */ }
                    return {
                        media: id,
                        to: edge.to && edge.to.constructor
                            ? edge.to.constructor.name
                            : '?'
                    };
                }),
                activeMapped: current ? state.sourceMap.has(current) : false,
                attempts: current ? (current.__ymHookAttempts || 0) : 0,
                failed: current ? !!current.__ymHookFailed : false,
                inFlight: current ? state.hookInFlight.has(current) : false,
                status: state.lastStatus,
                error: state.lastError,
                applied: state.filters.map(function (filter) {
                    return Math.round(filter.gain.value * 10) / 10;
                }),
                preamp: state.preamp
                    ? Math.round(state.preamp.gain.value * 100) / 100
                    : 0
            };
        }
    };

    document.addEventListener('keydown', function (event) {
        var target = event.target;
        if (target && (target.tagName === 'INPUT' ||
            target.tagName === 'TEXTAREA' ||
            target.isContentEditable)) {
            return;
        }
        if (event.code === 'Space' && !event.ctrlKey && !event.altKey && !event.metaKey) {
            event.preventDefault();
            event.stopPropagation();
            window.__ymEq.playPause();
        } else if (event.ctrlKey && event.code === 'ArrowRight') {
            event.preventDefault();
            event.stopPropagation();
            bridgeCall('action', 'next');
        } else if (event.ctrlKey && event.code === 'ArrowLeft') {
            event.preventDefault();
            event.stopPropagation();
            bridgeCall('action', 'prev');
        }
    }, true);

    ['pointerdown', 'keydown'].forEach(function (eventName) {
        document.addEventListener(eventName, resumeContexts, true);
    });

    function connectBridge() {
        if (state.bridge) {
            return;
        }
        if (typeof QWebChannel === 'undefined' ||
            !window.qt ||
            !window.qt.webChannelTransport) {
            setTimeout(connectBridge, 200);
            return;
        }
        new QWebChannel(window.qt.webChannelTransport, function (channel) {
            state.bridge = channel.objects.ymBridge;
            state.bridgeReady = true;
            bridgeCall('bridgeReady');
            status('ready', '');
            sendState();
            if (!state.pumping) {
                state.pumping = true;
                requestAnimationFrame(pump);
            }
        });
    }

    var scanScheduled = false;

    function scheduleScan() {
        if (scanScheduled) {
            return;
        }
        scanScheduled = true;
        setTimeout(function () {
            scanScheduled = false;
            scan();
        }, 250);
    }

    function boot() {
        installAdCleanup();
        scan();
        if (document.documentElement) {
            new MutationObserver(scheduleScan).observe(document.documentElement, {
                childList: true,
                subtree: true
            });
        }
        setInterval(scan, 2000);
        setInterval(sendState, 500);
        connectBridge();
        log('injected', location.href);
    }

    installMediaCapture();
    installGraphCapture();

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', boot, { once: true });
    } else {
        boot();
    }
})();
