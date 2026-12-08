/**
 * SDM Mouride — Moteur de Recherche & Filtrage Renforcé (Client)
 * - Normalisation Unicode NFD (accents français/wolof) + suppression tachkîl arabe
 * - Équivalences phonétiques mourides/wolof (kh/x, ou/u, dj/j, ch/sh, q/k, voyelles doubles)
 * - Recherche multi-mots dans n'importe quel ordre + tolérance faute de frappe (levenshtein<=1 sur >=5 car.)
 * - Score de pertinence pour trier les résultats exacts en tête
 */
(function (global) {
    'use strict';

    function normBasic(s) {
        if (!s) return '';
        return String(s)
            .toLowerCase()
            .normalize('NFD')
            .replace(/[\u0300-\u036f]/g, '')
            .replace(/[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]/g, '')
            .replace(/[أإآٱ]/g, 'ا')
            .replace(/ة/g, 'ه')
            .replace(/ى/g, 'ي')
            .replace(/ؤ/g, 'و')
            .replace(/ئ/g, 'ي')
            .replace(/[-_'"`’·./\\()\[\]{}«»:,;!?|]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim();
    }

    function normPhonetic(basic) {
        if (!basic) return '';
        return basic
            .replace(/kh/g, 'x')
            .replace(/gh/g, 'g')
            .replace(/ph/g, 'f')
            .replace(/ou/g, 'u')
            .replace(/dj/g, 'j')
            .replace(/dy/g, 'j')
            .replace(/ch/g, 's')
            .replace(/sh/g, 's')
            .replace(/c(?=[iey])/g, 's')
            .replace(/th/g, 't')
            .replace(/dh/g, 'd')
            .replace(/q/g, 'k')
            .replace(/([a-z])\1+/g, '$1');
    }

    function normLoose(phon) {
        if (!phon) return '';
        return phon
            .replace(/z/g, 's')
            .replace(/v/g, 'w')
            .replace(/c/g, 'k');
    }

    function isEditDist1OrLess(a, b) {
        const la = a.length, lb = b.length;
        if (Math.abs(la - lb) > 1) return false;
        let i = 0, j = 0, diffs = 0;
        while (i < la && j < lb) {
            if (a[i] === b[j]) {
                i++; j++;
            } else {
                if (++diffs > 1) return false;
                if (la > lb) i++;
                else if (lb > la) j++;
                else { i++; j++; }
            }
        }
        if (i < la || j < lb) diffs++;
        return diffs <= 1;
    }

    function prepare(title, extra) {
        const b = normBasic(title);
        const bx = normBasic(extra);
        const combinedB = bx ? (b + ' ' + bx) : b;
        const pTitle = normPhonetic(b);
        const pAll = normPhonetic(combinedB);
        const lAll = normLoose(pAll);
        return {
            b: b,
            ba: combinedB,
            pTitle: pTitle,
            p: pAll,
            l: lAll,
            wordsL: lAll ? lAll.split(' ') : [],
        };
    }

    function compileQuery(rawQ) {
        const b = normBasic(rawQ);
        if (!b) return null;
        const p = normPhonetic(b);
        const l = normLoose(p);
        return {
            b: b,
            p: p,
            l: l,
            tokensB: b.split(' ').filter(Boolean),
            tokensP: p.split(' ').filter(Boolean),
            tokensL: l.split(' ').filter(Boolean),
        };
    }

    function tokenMatchLoose(tok, textL, wordsL) {
        if (!tok) return true;
        if (textL.includes(tok)) return true;
        if (tok.length >= 5) {
            for (let i = 0; i < wordsL.length; i++) {
                const w = wordsL[i];
                if (w.length >= 4 && isEditDist1OrLess(tok, w)) return true;
            }
        }
        return false;
    }

    function scorePrepared(cq, prep) {
        if (!cq) return 1;
        if (!prep || !prep.ba) return 0;

        if (prep.b === cq.b) return 200;
        if (prep.b.startsWith(cq.b)) return 140;
        if (prep.b.includes(cq.b)) return 110;
        if (prep.ba.includes(cq.b)) return 90;

        if (prep.pTitle.startsWith(cq.p)) return 85;
        if (prep.p.includes(cq.p)) return 75;

        if (cq.tokensB.length > 1 && cq.tokensB.every((t) => prep.ba.includes(t))) {
            return 65;
        }
        if (cq.tokensP.every((t) => prep.p.includes(t))) {
            return 50;
        }
        if (cq.tokensL.every((t) => tokenMatchLoose(t, prep.l, prep.wordsL))) {
            return 30;
        }
        return 0;
    }

    function firstNormalizedLetter(str) {
        const b = normBasic(str);
        if (!b) return '';
        const m = b.match(/[a-z\u0621-\u064a]/);
        return m ? m[0].toUpperCase() : '';
    }

    global.SDMSearch = {
        normBasic: normBasic,
        normPhonetic: normPhonetic,
        normLoose: normLoose,
        prepare: prepare,
        compileQuery: compileQuery,
        scorePrepared: scorePrepared,
        firstNormalizedLetter: firstNormalizedLetter,
    };
})(window);
