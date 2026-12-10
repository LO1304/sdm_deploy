/**
 * SDM Mouride — Moteur de Lecture Continue Dolli en Streaming Progressif
 * Ouvre immédiatement le 1er Khassida (1-2s même sur réseau mobile lent)
 * sans attendre la fusion/téléchargement de toutes les répétitions.
 */
(function (global) {
  'use strict';

  function esc(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function buildCoverCard(title, items, onJumpItem) {
    const totalReps = items.reduce((acc, it) => acc + Math.max(1, parseInt(it.reps || 1, 10)), 0);
    const card = document.createElement('section');
    card.className = 'dolli-stream-cover';
    card.style.cssText =
      'width:100%;max-width:820px;border-radius:16px;padding:18px;margin-bottom:4px;' +
      'background:radial-gradient(circle at top right, rgba(250,204,21,0.16), transparent 60%), linear-gradient(155deg, rgba(6,38,26,0.96), rgba(8,18,13,0.98));' +
      'border:1px solid rgba(212,175,55,0.42);box-shadow:0 12px 30px rgba(0,0,0,0.4);color:#F8FAFC;';

    const headerHtml =
      '<div style="display:flex;align-items:flex-start;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:12px;">' +
        '<div style="min-width:0;flex:1;">' +
          '<div style="font-size:9.5px;font-weight:900;letter-spacing:0.18em;text-transform:uppercase;color:#FACC15;margin-bottom:4px;">SDM Mouride · Lecture Continue Dolli</div>' +
          `<h2 style="font-size:17px;font-weight:900;line-height:1.25;margin:0;color:#FFFFFF;">${esc(title || 'Mon Programme Dolli')}</h2>` +
        '</div>' +
        `<div style="display:flex;gap:6px;flex-shrink:0;">` +
          `<span style="padding:4px 10px;border-radius:999px;background:rgba(250,204,21,0.14);border:1px solid rgba(250,204,21,0.35);font-size:10.5px;font-weight:800;color:#FDE047;">${items.length} Khassida(s)</span>` +
          `<span style="padding:4px 10px;border-radius:999px;background:rgba(16,185,129,0.16);border:1px solid rgba(16,185,129,0.35);font-size:10.5px;font-weight:800;color:#6EE7B7;">${totalReps}× total</span>` +
        '</div>' +
      '</div>';

    const listWrap = document.createElement('div');
    listWrap.style.cssText = 'display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:6px;';

    items.forEach((it, idx) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.style.cssText =
        'display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;text-align:left;' +
        'padding:8px 10px;border-radius:11px;background:rgba(0,0,0,0.35);border:1px solid rgba(255,255,255,0.1);' +
        'color:#FFFFFF;font-size:11.5px;font-weight:700;cursor:pointer;';
      btn.innerHTML =
        `<span style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${idx + 1}. ${esc(it.titre)}</span>` +
        `<span style="flex-shrink:0;color:#FACC15;font-weight:900;font-size:11px;">${Math.max(1, parseInt(it.reps || 1, 10))}×</span>`;
      btn.addEventListener('click', () => {
        if (typeof onJumpItem === 'function') onJumpItem(idx, it.id);
      });
      listWrap.appendChild(btn);
    });

    card.innerHTML = headerHtml;
    card.appendChild(listWrap);
    return card;
  }

  function buildDividerBanner(orderNum, totalItems, item, repNum, repTotal, dividerMode) {
    const el = document.createElement('div');
    el.className = 'dolli-stream-divider';
    el.style.cssText =
      'width:100%;max-width:820px;padding:12px 14px;border-radius:13px;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;' +
      'background:linear-gradient(135deg, rgba(16,44,30,0.92), rgba(10,22,16,0.95));' +
      'border:1px solid rgba(212,175,55,0.38);color:#FDF6E7;';

    const leftText =
      dividerMode === 'each'
        ? `${orderNum}/${totalItems} · ${esc(item.titre)}`
        : `${orderNum}/${totalItems} · ${esc(item.titre)}`;
    const rightBadge =
      dividerMode === 'each'
        ? `Répétition ${repNum} / ${repTotal}`
        : `${repTotal} répétition(s)`;

    el.innerHTML =
      `<div style="min-width:0;flex:1;">` +
        `<div style="font-size:12.5px;font-weight:900;color:#FFFFFF;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${leftText}</div>` +
        (item.auteur ? `<div style="font-size:10px;color:#A7F3D0;font-weight:600;margin-top:2px;">${esc(item.auteur)}</div>` : '') +
      `</div>` +
      `<span style="padding:4px 10px;border-radius:999px;background:rgba(212,175,55,0.16);border:1px solid rgba(212,175,55,0.42);color:#FDE047;font-size:10.5px;font-weight:900;flex-shrink:0;">${rightBadge}</span>`;
    return el;
  }

  function buildRepPill(repNum, repTotal) {
    const pill = document.createElement('div');
    pill.style.cssText =
      'width:100%;max-width:820px;display:flex;align-items:center;gap:8px;padding:4px 6px;margin-top:2px;';
    pill.innerHTML =
      '<div style="flex:1;height:1px;background:rgba(212,175,55,0.28);"></div>' +
      `<span style="padding:3px 10px;border-radius:999px;background:rgba(212,175,55,0.12);border:1px solid rgba(212,175,55,0.35);color:#FDE047;font-size:10px;font-weight:800;">Répétition ${repNum} / ${repTotal}</span>` +
      '<div style="flex:1;height:1px;background:rgba(212,175,55,0.28);"></div>';
    return pill;
  }

  function createSingleDocEngine(opts, pdfDoc) {
    const container = opts.container;
    const scrollRoot = opts.scrollRoot || null;
    const totalPages = pdfDoc.numPages;
    const renderedCanvases = new Map();
    const rendering = new Set();
    let zoomFactor = opts.initialZoom || 1.0;
    let currentPage = Math.max(1, Math.min(totalPages, parseInt(opts.startPage || 1, 10)));
    let destroyed = false;
    let observer = null;

    async function renderSlot(p) {
      if (destroyed || p < 1 || p > totalPages || renderedCanvases.has(p) || rendering.has(p)) return;
      const slot = container.querySelector(`.dolli-page-slot[data-page-num="${p}"]`);
      if (!slot) return;
      rendering.add(p);
      try {
        const page = await pdfDoc.getPage(p);
        if (destroyed) return;
        const containerW = Math.max(280, Math.min(820, (container.clientWidth || 760) - 8));
        const unscaledVp = page.getViewport({ scale: 1 });
        const baseScale = containerW / unscaledVp.width;
        const dpr = Math.min(1.45, window.devicePixelRatio || 1);
        let scale = baseScale * zoomFactor * dpr;
        if (unscaledVp.width * unscaledVp.height * scale * scale > 2200000) {
          scale = Math.sqrt(2200000 / (unscaledVp.width * unscaledVp.height));
        }
        const vp = page.getViewport({ scale });

        const canvas = document.createElement('canvas');
        canvas.width = Math.floor(vp.width);
        canvas.height = Math.floor(vp.height);
        canvas.style.width = '100%';
        canvas.style.height = 'auto';
        canvas.style.display = 'block';

        await page.render({ canvasContext: canvas.getContext('2d', { alpha: false }), viewport: vp }).promise;
        try { page.cleanup(); } catch (e) {}
        if (destroyed) { canvas.width = 0; canvas.height = 0; return; }

        slot.querySelectorAll('canvas').forEach((c) => { c.width = 0; c.height = 0; c.remove(); });
        slot.prepend(canvas);
        slot.style.minHeight = 'auto';
        renderedCanvases.delete(p);
        renderedCanvases.set(p, slot);

        if (renderedCanvases.size > 10) {
          for (const [oldP, oldSlot] of renderedCanvases) {
            if (Math.abs(oldP - p) > 5) {
              const h = oldSlot.offsetHeight;
              if (h > 100) oldSlot.style.minHeight = h + 'px';
              oldSlot.querySelectorAll('canvas').forEach((c) => { c.width = 0; c.height = 0; c.remove(); });
              renderedCanvases.delete(oldP);
            }
          }
        }
      } catch (e) {
      } finally {
        rendering.delete(p);
      }
    }

    function renderAround(center) {
      [center - 1, center, center + 1, center + 2].forEach((p) => {
        if (p >= 1 && p <= totalPages) renderSlot(p);
      });
    }

    function reportStatus(p) {
      currentPage = p;
      if (typeof opts.onStatus === 'function') {
        opts.onStatus({
          currentPage: p,
          totalPages: totalPages,
          loadedUnique: 1,
          totalUnique: 1,
          loadingComplete: true,
          isOfflineBundle: true,
        });
      }
    }

    async function init() {
      const firstPage = await pdfDoc.getPage(1);
      if (destroyed) return;
      const vp1 = firstPage.getViewport({ scale: 1 });
      const estW = Math.max(280, Math.min(820, (container.clientWidth || 760) - 8));
      const estH = Math.round(estW * (vp1.height / vp1.width));

      container.innerHTML = '';
      const frag = document.createDocumentFragment();
      for (let p = 1; p <= totalPages; p++) {
        const slot = document.createElement('div');
        slot.className = 'dolli-page-slot';
        slot.dataset.pageNum = String(p);
        slot.style.minHeight = estH + 'px';
        slot.innerHTML = `<span class="dolli-page-badge">p.${p}</span>`;
        frag.appendChild(slot);
      }
      container.appendChild(frag);

      if ('IntersectionObserver' in window) {
        observer = new IntersectionObserver(
          (entries) => {
            entries.forEach((en) => {
              if (!en.isIntersecting) return;
              const p = parseInt(en.target.dataset.pageNum, 10);
              renderSlot(p);
              if (en.intersectionRatio > 0.2) reportStatus(p);
            });
          },
          { root: scrollRoot, rootMargin: '850px 0px', threshold: [0.05, 0.25] }
        );
        container.querySelectorAll('.dolli-page-slot').forEach((s) => observer.observe(s));
      }

      if (typeof opts.onTocUpdate === 'function') {
        try {
          const outline = await pdfDoc.getOutline();
          if (outline && outline.length) {
            const tocEntries = [];
            for (const item of outline) {
              let pageIdx = 1;
              try {
                let dest = item.dest;
                if (typeof dest === 'string') dest = await pdfDoc.getDestination(dest);
                if (Array.isArray(dest) && dest[0]) pageIdx = (await pdfDoc.getPageIndex(dest[0])) + 1;
              } catch (e) {}
              tocEntries.push({
                label: item.title,
                pageNumber: pageIdx,
                loaded: true,
                onJump: () => jumpToPage(pageIdx),
              });
              if (Array.isArray(item.items)) {
                for (const sub of item.items.slice(0, 20)) {
                  let sp = pageIdx;
                  try {
                    let sDest = sub.dest;
                    if (typeof sDest === 'string') sDest = await pdfDoc.getDestination(sDest);
                    if (Array.isArray(sDest) && sDest[0]) sp = (await pdfDoc.getPageIndex(sDest[0])) + 1;
                  } catch (e) {}
                  tocEntries.push({
                    label: sub.title,
                    isSub: true,
                    pageNumber: sp,
                    loaded: true,
                    onJump: () => jumpToPage(sp),
                  });
                }
              }
            }
            opts.onTocUpdate(tocEntries);
          } else {
            opts.onTocUpdate([]);
          }
        } catch (e) {}
      }

      reportStatus(currentPage);
      if (currentPage > 1) {
        setTimeout(() => jumpToPage(currentPage), 80);
      } else {
        renderAround(1);
      }
    }

    function jumpToPage(pageNum) {
      const p = Math.max(1, Math.min(totalPages, parseInt(pageNum, 10) || 1));
      const slot = container.querySelector(`.dolli-page-slot[data-page-num="${p}"]`);
      if (slot) {
        slot.scrollIntoView({ behavior: 'smooth', block: 'start' });
        renderAround(p);
        reportStatus(p);
      }
    }

    init();

    return {
      jumpToPage,
      setZoom(nextZoom) {
        zoomFactor = Math.max(0.7, Math.min(2.0, nextZoom));
        renderedCanvases.clear();
        container.querySelectorAll('.dolli-page-slot canvas').forEach((c) => c.remove());
        renderAround(currentPage);
      },
      getZoom: () => zoomFactor,
      getTotalPages: () => totalPages,
      prioritizeKh: () => {},
      destroy() {
        destroyed = true;
        if (observer) try { observer.disconnect(); } catch (e) {}
        renderedCanvases.clear();
      },
    };
  }

  function createStreamingEngine(opts) {
    const container = opts.container;
    const scrollRoot = opts.scrollRoot || null;
    const items = Array.isArray(opts.items) ? opts.items : [];
    const dividerMode = ['section', 'each', 'none'].includes(opts.dividerMode) ? opts.dividerMode : 'section';
    const includeCover = opts.includeCover !== false;
    const startPage = Math.max(1, parseInt(opts.startPage || 1, 10));

    const uniqueMap = new Map();
    const uniqueOrder = [];
    items.forEach((it) => {
      const kid = Number(it.id);
      if (!kid || uniqueMap.has(kid)) return;
      uniqueMap.set(kid, it);
      uniqueOrder.push(kid);
    });

    const docsByKhId = new Map();
    const failedKhIds = new Map();
    const repGroups = []; // { occIdx, repNum, repTotal, khId, khItem, anchorEl, wrapEl, hydrated }
    const renderedSlots = new Map(); // slotKey -> slotEl
    const renderQueue = new Set();

    let slotCounter = 0;
    let totalLoadedPages = 0;
    let currentPage = 1;
    let zoomFactor = opts.initialZoom || 1.0;
    let destroyed = false;
    let didInitialJump = startPage <= 1;
    let userHasScrolled = false;
    let observer = null;
    let pendingQueue = uniqueOrder.slice(1);
    let activeWorkers = 0;
    let firstLoadedDone = false;

    const scrollTarget = scrollRoot || window;
    const onUserScroll = () => {
      userHasScrolled = true;
    };
    scrollTarget.addEventListener('scroll', onUserScroll, { passive: true, once: true });

    function getStatusSnapshot() {
      return {
        currentPage,
        totalPages: totalLoadedPages,
        loadedUnique: docsByKhId.size,
        totalUnique: uniqueOrder.length,
        loadingComplete: docsByKhId.size + failedKhIds.size >= uniqueOrder.length,
        isOfflineBundle: false,
      };
    }

    function emitStatus() {
      if (typeof opts.onStatus === 'function') {
        opts.onStatus(getStatusSnapshot());
      }
    }

    function emitToc() {
      if (typeof opts.onTocUpdate !== 'function') return;
      const entries = [];
      let lastOcc = -1;
      repGroups.forEach((grp) => {
        if (grp.occIdx !== lastOcc) {
          lastOcc = grp.occIdx;
          entries.push({
            label: `${grp.occIdx + 1}. ${grp.khItem.titre} (${grp.repTotal}×)`,
            pageNumber: grp.firstGlobalPage || null,
            loaded: grp.hydrated,
            khId: grp.khId,
            isSub: false,
            onJump: () => jumpToGroup(grp),
          });
        }
        if (grp.repTotal > 1) {
          entries.push({
            label: `Répétition ${grp.repNum} / ${grp.repTotal}`,
            pageNumber: grp.firstGlobalPage || null,
            loaded: grp.hydrated,
            khId: grp.khId,
            isSub: true,
            onJump: () => jumpToGroup(grp),
          });
        }
      });
      opts.onTocUpdate(entries);
    }

    function buildSkeletonDom() {
      container.innerHTML = '';
      const frag = document.createDocumentFragment();

      if (includeCover && items.length) {
        const cover = buildCoverCard(opts.title, items, (occIdx, khId) => {
          const targetGrp = repGroups.find((g) => g.occIdx === occIdx);
          if (targetGrp) jumpToGroup(targetGrp);
          prioritizeKh(khId);
        });
        frag.appendChild(cover);
      }

      items.forEach((it, occIdx) => {
        const kid = Number(it.id);
        const reps = Math.max(1, parseInt(it.reps || 1, 10));
        let occAnchor = null;

        if (dividerMode === 'section') {
          occAnchor = buildDividerBanner(occIdx + 1, items.length, it, 1, reps, 'section');
          frag.appendChild(occAnchor);
        }

        for (let r = 1; r <= reps; r++) {
          let repAnchor = null;
          if (dividerMode === 'each') {
            repAnchor = buildDividerBanner(occIdx + 1, items.length, it, r, reps, 'each');
            frag.appendChild(repAnchor);
          } else if (dividerMode === 'section' && reps > 1 && r > 1) {
            repAnchor = buildRepPill(r, reps);
            frag.appendChild(repAnchor);
          } else if (dividerMode === 'none' && r === 1) {
            repAnchor = document.createElement('div');
            repAnchor.style.cssText =
              'width:100%;max-width:820px;font-size:11px;font-weight:800;color:#FACC15;padding:4px 4px 0;';
            repAnchor.textContent = `${occIdx + 1}. ${it.titre} (${reps}×)`;
            frag.appendChild(repAnchor);
          }

          const wrap = document.createElement('div');
          wrap.className = 'dolli-rep-slots';
          wrap.dataset.khId = String(kid);
          wrap.style.cssText = 'width:100%;display:flex;flex-direction:column;align-items:center;gap:12px;';

          const ph = document.createElement('div');
          ph.className = 'dolli-stream-placeholder';
          ph.style.cssText =
            'width:100%;max-width:820px;padding:18px 14px;border-radius:12px;text-align:center;' +
            'background:rgba(255,255,255,0.04);border:1px dashed rgba(212,175,55,0.28);color:#CBD5E1;font-size:12px;font-weight:700;cursor:pointer;';
          ph.innerHTML =
            `<i class="fa-solid fa-spinner fa-spin" style="color:#FACC15;margin-right:6px;"></i>` +
            `Préparation de « ${esc(it.titre)} »` + (reps > 1 ? ` (rép. ${r}/${reps})` : '') + '…';
          ph.addEventListener('click', () => prioritizeKh(kid));
          wrap.appendChild(ph);
          frag.appendChild(wrap);

          repGroups.push({
            occIdx,
            repNum: r,
            repTotal: reps,
            khId: kid,
            khItem: it,
            anchorEl: repAnchor || occAnchor || wrap,
            wrapEl: wrap,
            hydrated: false,
            firstGlobalPage: null,
          });
        }
      });

      container.appendChild(frag);
      emitToc();
      emitStatus();
    }

    async function renderSlot(slot) {
      if (destroyed || !slot || !slot._pdfDoc) return;
      const key = slot.dataset.slotKey;
      if (renderedSlots.has(key) || renderQueue.has(key)) return;
      renderQueue.add(key);
      try {
        const page = await slot._pdfDoc.getPage(slot._localPage);
        if (destroyed) return;
        const containerW = Math.max(280, Math.min(820, (container.clientWidth || 760) - 8));
        const unscaledVp = page.getViewport({ scale: 1 });
        const baseScale = containerW / unscaledVp.width;
        const dpr = Math.min(1.45, window.devicePixelRatio || 1);
        let scale = baseScale * zoomFactor * dpr;
        if (unscaledVp.width * unscaledVp.height * scale * scale > 2200000) {
          scale = Math.sqrt(2200000 / (unscaledVp.width * unscaledVp.height));
        }
        const vp = page.getViewport({ scale });

        const canvas = document.createElement('canvas');
        canvas.width = Math.floor(vp.width);
        canvas.height = Math.floor(vp.height);
        canvas.style.width = '100%';
        canvas.style.height = 'auto';
        canvas.style.display = 'block';

        await page.render({ canvasContext: canvas.getContext('2d', { alpha: false }), viewport: vp }).promise;
        try { page.cleanup(); } catch (e) {}
        if (destroyed) { canvas.width = 0; canvas.height = 0; return; }

        slot.querySelectorAll('canvas').forEach((c) => { c.width = 0; c.height = 0; c.remove(); });
        slot.prepend(canvas);
        slot.style.minHeight = 'auto';
        renderedSlots.delete(key);
        renderedSlots.set(key, slot);

        const curG = parseInt(slot.dataset.pageNum || String(currentPage), 10) || currentPage;
        if (renderedSlots.size > 10) {
          for (const [oldK, oldSlot] of renderedSlots) {
            const oldG = parseInt(oldSlot.dataset.pageNum || '0', 10) || 0;
            if (Math.abs(oldG - curG) > 5) {
              const h = oldSlot.offsetHeight;
              if (h > 100) oldSlot.style.minHeight = h + 'px';
              oldSlot.querySelectorAll('canvas').forEach((c) => { c.width = 0; c.height = 0; c.remove(); });
              renderedSlots.delete(oldK);
            }
          }
        }
      } catch (e) {
      } finally {
        renderQueue.delete(key);
      }
    }

    function renderAroundGlobal(globalPage) {
      const target = Math.max(1, parseInt(globalPage, 10) || 1);
      [target - 1, target, target + 1, target + 2].forEach((gp) => {
        const sl = container.querySelector(`.dolli-page-slot[data-page-num="${gp}"]`);
        if (sl) renderSlot(sl);
      });
    }

    function ensureObserver() {
      if (observer || !('IntersectionObserver' in window)) return;
      observer = new IntersectionObserver(
        (entries) => {
          entries.forEach((en) => {
            if (!en.isIntersecting) return;
            const slot = en.target;
            renderSlot(slot);
            if (en.intersectionRatio > 0.2) {
              const gp = parseInt(slot.dataset.pageNum || '1', 10) || 1;
              if (gp !== currentPage) {
                currentPage = gp;
                emitStatus();
              }
            }
          });
        },
        { root: scrollRoot, rootMargin: '850px 0px', threshold: [0.05, 0.25] }
      );
    }

    function renumberAllSlots() {
      const allSlots = container.querySelectorAll('.dolli-page-slot');
      totalLoadedPages = allSlots.length;
      allSlots.forEach((sl, idx) => {
        const gp = idx + 1;
        sl.dataset.pageNum = String(gp);
        const b = sl.querySelector('.dolli-page-badge');
        if (b) b.textContent = `p.${gp}`;
      });
      repGroups.forEach((grp) => {
        if (grp.hydrated) {
          const first = grp.wrapEl.querySelector('.dolli-page-slot');
          grp.firstGlobalPage = first ? parseInt(first.dataset.pageNum || '1', 10) : null;
        }
      });
    }

    async function hydrateKhId(kid, pdfDoc) {
      if (destroyed) return;
      const numPages = pdfDoc.numPages;
      const firstPage = await pdfDoc.getPage(1);
      if (destroyed) return;
      const vp1 = firstPage.getViewport({ scale: 1 });
      const estW = Math.max(280, Math.min(820, (container.clientWidth || 760) - 8));
      const estH = Math.round(estW * (vp1.height / vp1.width));

      ensureObserver();
      const targetGroups = repGroups.filter((g) => g.khId === kid && !g.hydrated);
      targetGroups.forEach((grp) => {
        grp.wrapEl.innerHTML = '';
        const frag = document.createDocumentFragment();
        for (let p = 1; p <= numPages; p++) {
          slotCounter += 1;
          const slot = document.createElement('div');
          slot.className = 'dolli-page-slot';
          slot.dataset.slotKey = 's' + slotCounter;
          slot.style.minHeight = estH + 'px';
          slot._pdfDoc = pdfDoc;
          slot._localPage = p;
          slot.innerHTML = `<span class="dolli-page-badge">p.${p}</span>`;
          frag.appendChild(slot);
          if (observer) observer.observe(slot);
        }
        grp.wrapEl.appendChild(frag);
        grp.hydrated = true;
      });

      renumberAllSlots();
      emitToc();
      emitStatus();

      if (!didInitialJump && totalLoadedPages >= startPage && !userHasScrolled) {
        didInitialJump = true;
        setTimeout(() => jumpToPage(startPage), 60);
      } else if (renderedSlots.size === 0) {
        renderAroundGlobal(1);
      }
    }

    function markKhError(kid) {
      if (destroyed) return;
      const it = uniqueMap.get(kid) || { titre: 'Khassida' };
      repGroups
        .filter((g) => g.khId === kid && !g.hydrated)
        .forEach((grp) => {
          grp.wrapEl.innerHTML = '';
          const errCard = document.createElement('div');
          errCard.style.cssText =
            'width:100%;max-width:820px;padding:18px;border-radius:12px;text-align:center;' +
            'background:rgba(127,29,29,0.22);border:1px solid rgba(248,113,113,0.4);color:#FECACA;font-size:12px;font-weight:700;';
          errCard.innerHTML =
            `<div style="margin-bottom:8px;">Impossible de charger « ${esc(it.titre)} » pour le moment.</div>` +
            `<button type="button" class="dolli-retry-kh" style="padding:7px 14px;border-radius:999px;background:#FACC15;color:#000;border:none;font-size:11px;font-weight:900;cursor:pointer;margin-right:6px;">Réessayer</button>` +
            (opts.fallbackPdfUrl
              ? `<a href="${esc(opts.fallbackPdfUrl)}?download=1" data-no-pjax="1" style="padding:7px 14px;border-radius:999px;background:rgba(255,255,255,0.12);color:#fff;font-size:11px;font-weight:800;text-decoration:none;">Télécharger PDF</a>`
              : '');
          const retryBtn = errCard.querySelector('.dolli-retry-kh');
          if (retryBtn) {
            retryBtn.addEventListener('click', () => {
              failedKhIds.delete(kid);
              prioritizeKh(kid);
            });
          }
          grp.wrapEl.appendChild(errCard);
        });
      emitStatus();
    }

    async function fetchAndHydrateKh(kid) {
      if (destroyed || docsByKhId.has(kid)) return;
      const item = uniqueMap.get(kid);
      if (!item) return;

      try {
        let ab = null;
        if (window.SDMOfflineVault && opts.offlineSingleFallback !== false) {
          try {
            const offBuf = await window.SDMOfflineVault.getOfflineArrayBuffer('khassida', String(kid));
            if (offBuf && offBuf.byteLength > 500) ab = offBuf;
          } catch (e) {}
        }

        if (!ab) {
          const url = item.proxyUrl || `/proxy-pdf/khassida/${kid}/`;
          const resp = await fetch(url, { credentials: 'same-origin' });
          if (!resp.ok) throw new Error('http-' + resp.status);
          ab = await resp.arrayBuffer();
        }
        if (destroyed) return;
        const pdfDoc = await global.pdfjsLib.getDocument({ data: ab }).promise;
        if (destroyed) return;
        docsByKhId.set(kid, pdfDoc);
        failedKhIds.delete(kid);
        await hydrateKhId(kid, pdfDoc);
      } catch (e) {
        failedKhIds.set(kid, e);
        markKhError(kid);
      }
    }

    function pumpQueue() {
      if (destroyed) return;
      const conn = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
      const isSlowNet = conn && /2g/.test(String(conn.effectiveType || ''));
      const maxWorkers = isSlowNet ? 1 : 2;
      while (activeWorkers < maxWorkers && pendingQueue.length > 0) {
        const nextKid = pendingQueue.shift();
        if (!nextKid || docsByKhId.has(nextKid)) continue;
        activeWorkers += 1;
        fetchAndHydrateKh(nextKid).finally(() => {
          activeWorkers -= 1;
          pumpQueue();
        });
      }
    }

    function prioritizeKh(kid) {
      const idNum = Number(kid);
      if (!idNum || docsByKhId.has(idNum)) return;
      pendingQueue = pendingQueue.filter((x) => x !== idNum);
      pendingQueue.unshift(idNum);
      if (firstLoadedDone) pumpQueue();
    }

    function jumpToGroup(grp) {
      if (!grp) return;
      if (grp.firstGlobalPage) {
        jumpToPage(grp.firstGlobalPage);
      } else {
        prioritizeKh(grp.khId);
        if (grp.anchorEl) grp.anchorEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }

    function jumpToPage(pageNum) {
      const p = Math.max(1, Math.min(Math.max(1, totalLoadedPages), parseInt(pageNum, 10) || 1));
      const slot = container.querySelector(`.dolli-page-slot[data-page-num="${p}"]`);
      if (slot) {
        slot.scrollIntoView({ behavior: 'smooth', block: 'start' });
        renderAroundGlobal(p);
        currentPage = p;
        emitStatus();
      }
    }

    async function start() {
      buildSkeletonDom();
      if (!uniqueOrder.length) return;
      await fetchAndHydrateKh(uniqueOrder[0]);
      firstLoadedDone = true;
      pumpQueue();
    }

    start();

    return {
      jumpToPage,
      prioritizeKh,
      setZoom(nextZoom) {
        zoomFactor = Math.max(0.7, Math.min(2.0, nextZoom));
        renderedSlots.clear();
        container.querySelectorAll('.dolli-page-slot canvas').forEach((c) => c.remove());
        renderAroundGlobal(currentPage);
      },
      getZoom: () => zoomFactor,
      getTotalPages: () => totalLoadedPages,
      destroy() {
        destroyed = true;
        scrollTarget.removeEventListener('scroll', onUserScroll);
        if (observer) try { observer.disconnect(); } catch (e) {}
        renderedSlots.clear();
        docsByKhId.clear();
        pendingQueue = [];
      },
    };
  }

  async function mount(opts) {
    if (!opts || !opts.container || !global.pdfjsLib) return null;

    if (opts.preloadedArrayBuffer && opts.preloadedArrayBuffer.byteLength > 500) {
      if (typeof opts.onOfflineDetected === 'function') opts.onOfflineDetected(opts.preloadedArrayBuffer);
      const pdfDoc = await global.pdfjsLib.getDocument({ data: opts.preloadedArrayBuffer }).promise;
      return createSingleDocEngine(opts, pdfDoc);
    }

    if (opts.offlineRecueilId && global.SDMOfflineVault) {
      try {
        const offBuf = await global.SDMOfflineVault.getOfflineArrayBuffer('dolli', String(opts.offlineRecueilId));
        if (offBuf && offBuf.byteLength > 500) {
          if (typeof opts.onOfflineDetected === 'function') opts.onOfflineDetected(offBuf);
          const pdfDoc = await global.pdfjsLib.getDocument({ data: offBuf }).promise;
          return createSingleDocEngine(opts, pdfDoc);
        }
      } catch (e) {}
    }

    if (Array.isArray(opts.items) && opts.items.length > 0) {
      return createStreamingEngine(opts);
    }

    if (opts.fallbackPdfUrl) {
      const resp = await fetch(opts.fallbackPdfUrl, { credentials: 'same-origin' });
      if (!resp.ok) throw new Error('pdf-fetch-failed');
      const ab = await resp.arrayBuffer();
      const pdfDoc = await global.pdfjsLib.getDocument({ data: ab }).promise;
      return createSingleDocEngine(opts, pdfDoc);
    }

    return null;
  }

  global.SDMDolliStreamReader = { mount };
})(window);
