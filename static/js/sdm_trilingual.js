/**
 * Helper partage d'affichage trilingue (Arabe vocalise / Francais / Wolof)
 * pour Masaalik-ul Jinaan, Tazawwudu-c-Cighar et Nahju Qada'il Haj.
 */
(function (global) {
    'use strict';

    function esc(s) {
        return String(s || '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

    function langFlags(lang) {
        const l = lang || 'all';
        return {
            showAr: l === 'all' || l === 'ar_wo' || l === 'both' || l === 'ar',
            showFr: l === 'all' || l === 'both' || l === 'fr',
            showWo: l === 'all' || l === 'ar_wo' || l === 'wo',
        };
    }

    function loadPrefs(v3Key, legacyV2Key, defaults) {
        const base = Object.assign(
            { lang: 'all', arFont: 'naskh', parchment: false, arPx: 21, frPx: 14.5 },
            defaults || {}
        );
        try {
            const rawV3 = localStorage.getItem(v3Key);
            if (rawV3) {
                return Object.assign({}, base, JSON.parse(rawV3) || {});
            }
            if (legacyV2Key) {
                const rawV2 = localStorage.getItem(legacyV2Key);
                if (rawV2) {
                    const old = JSON.parse(rawV2) || {};
                    const migrated = Object.assign({}, base, old, { lang: 'all' });
                    localStorage.setItem(v3Key, JSON.stringify(migrated));
                    return migrated;
                }
            }
        } catch (e) {}
        return base;
    }

    function renderLangButtons(fnName, btnCls) {
        const opts = [
            ['all', 'AR·FR·WO'],
            ['ar_wo', 'AR + WO'],
            ['both', 'AR + FR'],
            ['wo', 'Wolof'],
            ['fr', 'FR'],
            ['ar', 'عربي'],
        ];
        return opts.map(function (pair, idx) {
            const code = pair[0];
            const label = pair[1];
            const active = idx === 0 ? ' active' : '';
            return '<button type="button" data-lang="' + code + '" data-l="' + code + '" onclick="' + fnName + '(\'' + code + '\')" class="' + btnCls + active + ' px-2 py-1 rounded-lg bg-white/6 border border-white/12 text-white/75">' + label + '</button>';
        }).join('');
    }

    function renderWolofBlock(v, frPx, showLabel) {
        const wo = String((v && v.wo) || '').trim();
        if (!wo) return '';
        const vnum = (v && (v.num || v.n)) || '';
        const px = Number(frPx || 14.5);
        const lbl = showLabel
            ? '<span class="sdm-wo-lbl text-[9.5px] font-black uppercase tracking-widest text-amber-300 block mb-1">۞ Tekki ci Wolof' + (vnum ? ' · Verset ' + esc(vnum) : '') + '</span>'
            : '<span class="sdm-wo-lbl text-[9px] font-black uppercase tracking-widest text-amber-300/90 block mb-0.5">۞ Wolof</span>';
        return (
            '<div class="sdm-wo-box rounded-xl px-3.5 py-2.5 border border-amber-400/25 bg-amber-500/[0.07]">' +
                lbl +
                '<p class="sdm-wo-text text-amber-50/95 leading-[1.72] font-medium" style="font-size:' + px + 'px;">' + esc(wo) + '</p>' +
            '</div>'
        );
    }

    function formatCopyText(bookTitle, v, lang) {
        const f = langFlags(lang);
        const num = v.num || v.n || '';
        const arLine = (v.h1 && v.h2) ? (v.h1 + '  ۞  ' + v.h2) : (v.h1 || v.h2 || v.ar || '');
        const frLine = String(v.fr || v.texte || '').trim();
        const woLine = String(v.wo || '').trim();
        const parts = ['۞ ' + bookTitle + (num ? ' · v.' + num : '')];
        if (f.showAr && arLine) parts.push(arLine);
        if (f.showFr && frLine) parts.push('FR : ' + frLine);
        if (f.showWo && woLine) parts.push('WO : ' + woLine);
        if (!f.showWo && !f.showFr && !f.showAr) {
            if (arLine) parts.push(arLine);
            if (frLine) parts.push(frLine);
        }
        parts.push('— Cheikh Ahmadou Bamba (KLM)');
        return parts.join('\n');
    }

    function syncIntroBlocks(lang) {
        const f = langFlags(lang);
        document.querySelectorAll('.sdm-intro-card').forEach(function (card) {
            card.querySelectorAll('.sdm-intro-ar').forEach(function (el) { el.classList.toggle('hidden', !f.showAr); });
            card.querySelectorAll('.sdm-intro-fr').forEach(function (el) { el.classList.toggle('hidden', !f.showFr); });
            card.querySelectorAll('.sdm-intro-wo').forEach(function (el) { el.classList.toggle('hidden', !f.showWo); });
        });
    }

    document.addEventListener('click', function (e) {
        const btn = e.target && e.target.closest ? e.target.closest('[data-lang]') : null;
        if (!btn) return;
        const lang = btn.getAttribute('data-lang');
        if (lang) {
            requestAnimationFrame(function () { syncIntroBlocks(lang); });
        }
    });

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function () {
            const active = document.querySelector('[data-lang].active');
            if (active) syncIntroBlocks(active.getAttribute('data-lang'));
        });
    } else {
        const active = document.querySelector('[data-lang].active');
        if (active) syncIntroBlocks(active.getAttribute('data-lang'));
    }

    global.SDMTrilingual = {
        langFlags: langFlags,
        loadPrefs: loadPrefs,
        renderLangButtons: renderLangButtons,
        renderWolofBlock: renderWolofBlock,
        formatCopyText: formatCopyText,
        syncIntroBlocks: syncIntroBlocks,
    };
})(window);
