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
            .replace(/oo/g, 'u')
            .replace(/ee/g, 'i')
            .replace(/ie/g, 'i')
            .replace(/y/g, 'i')
            .replace(/tch/g, 'j')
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

    function damerauWithin(a, b, maxDist) {
        const la = a.length, lb = b.length;
        if (Math.abs(la - lb) > maxDist) return false;
        if (a === b) return true;
        if (maxDist <= 0) return false;
        const d = Array.from({ length: la + 1 }, () => new Array(lb + 1).fill(0));
        for (let i = 0; i <= la; i++) d[i][0] = i;
        for (let j = 0; j <= lb; j++) d[0][j] = j;
        for (let i = 1; i <= la; i++) {
            for (let j = 1; j <= lb; j++) {
                const cost = a[i - 1] === b[j - 1] ? 0 : 1;
                let v = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost);
                if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
                    v = Math.min(v, d[i - 2][j - 2] + 1);
                }
                d[i][j] = v;
            }
        }
        return d[la][lb] <= maxDist;
    }

    function subseqRatio(needle, haystack) {
        if (!needle || !haystack || needle.length < 4) return 0;
        let ni = 0;
        const nl = needle.length;
        for (let hi = 0; hi < haystack.length; hi++) {
            if (haystack[hi] === needle[ni]) {
                ni++;
                if (ni === nl) return 1;
            }
        }
        return ni / nl;
    }

    function prepare(title, extra) {
        const b = normBasic(title);
        const bx = normBasic(extra);
        const combinedB = bx ? (b + ' ' + bx) : b;
        const pTitle = normPhonetic(b);
        const pAll = normPhonetic(combinedB);
        const lAll = normLoose(pAll);
        const lTitle = normLoose(pTitle);
        return {
            b: b,
            ba: combinedB,
            pTitle: pTitle,
            p: pAll,
            l: lAll,
            joinedL: lAll.replace(/\s+/g, ''),
            joinedTitleL: lTitle.replace(/\s+/g, ''),
            wordsL: lAll ? lAll.split(' ').filter(w => w.length >= 2) : [],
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
            joinedL: l.replace(/\s+/g, ''),
            tokensB: b.split(' ').filter(Boolean),
            tokensP: p.split(' ').filter(Boolean),
            tokensL: l.split(' ').filter(Boolean),
        };
    }

    function tokenMatchLoose(tok, prep) {
        if (!tok) return true;
        if (prep.l.includes(tok) || (prep.joinedL && prep.joinedL.includes(tok))) return true;
        const maxDist = tok.length >= 6 ? 2 : (tok.length >= 3 ? 1 : 0);
        if (maxDist > 0) {
            for (let i = 0; i < prep.wordsL.length; i++) {
                const w = prep.wordsL[i];
                if (w.length >= tok.length && Math.abs(w.length - tok.length) <= maxDist + 2 && w.slice(0, 3) === tok.slice(0, 3)) {
                    if (damerauWithin(tok, w.slice(0, tok.length), 1)) return true;
                }
                if (Math.abs(w.length - tok.length) <= maxDist && damerauWithin(tok, w, maxDist)) return true;
            }
        }
        if (tok.length >= 5 && prep.joinedL && subseqRatio(tok, prep.joinedL) >= 0.85) return true;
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
        if (cq.tokensL.every((t) => tokenMatchLoose(t, prep))) {
            return 35;
        }
        if (cq.joinedL && cq.joinedL.length >= 5 && prep.joinedTitleL && damerauWithin(cq.joinedL, prep.joinedTitleL, 2)) {
            return 28;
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
