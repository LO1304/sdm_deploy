/*
 * SDM Premium - Script Global
 * Centralisation des animations du background étoilé et logique commune
 */

document.addEventListener("DOMContentLoaded", function () {
    // 1. Initialiser AOS (si présent sur la page)
    if (typeof AOS !== 'undefined') {
        AOS.init({
            once: true,
            offset: 10,
            duration: 800,
            easing: 'ease-out-cubic',
        });
    }

    // 2. Initialiser le Canvas Etoilé (allégé mobile & en pause en arrière-plan)
    initCosmos();

    // 3. Gérer les Toast Messages
    initToasts();

    // 4. Micro-retour haptique natif Android sur la barre de navigation
    document.querySelectorAll('.nav-island .nav-item, .m-icon-pill').forEach(el => {
        el.addEventListener('click', () => {
            try { if (navigator.vibrate) navigator.vibrate(6); } catch (e) {}
        });
    });
});

/* ── CANVAS ÉTOILES (DÉSACTIVÉ SUR MOBILE POUR 60FPS BATTERIE & FLUIDITÉ NATIVE) ── */
function initCosmos() {
    const c = document.getElementById('sdm-cosmos');
    if (!c) return;
    if (window.innerWidth < 768 || (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches)) {
        c.style.display = 'none';
        return;
    }
    const ctx = c.getContext('2d');
    let W, H, P = [];
    let rafId = null;

    function resize() {
        W = c.width = window.innerWidth;
        H = c.height = window.innerHeight;
    }

    function mk() {
        return {
            x: Math.random() * W,
            y: Math.random() * H,
            r: Math.random() * 1.05 + 0.25,
            a: Math.random() * 0.45 + 0.04,
            da: (Math.random() * 0.003 + 0.001) * (Math.random() > 0.5 ? 1 : -1),
            vx: (Math.random() - 0.5) * 0.05,
            vy: (Math.random() - 0.5) * 0.05,
            gold: Math.random() > 0.8
        };
    }

    function init() {
        resize();
        const count = window.innerWidth < 1024 ? 28 : 42;
        P = Array.from({ length: count }, mk);
    }

    let lastFrameTs = 0;
    function draw(ts) {
        if (document.hidden) {
            rafId = null;
            return;
        }
        rafId = requestAnimationFrame(draw);
        if (ts && (ts - lastFrameTs) < 42) return;
        lastFrameTs = ts || performance.now();

        ctx.clearRect(0, 0, W, H);
        for (let i = 0; i < P.length; i++) {
            const p = P[i];
            p.a = Math.max(0.04, Math.min(0.55, p.a + p.da));
            if (p.a >= 0.55 || p.a <= 0.04) p.da *= -1;
            p.x = (p.x + p.vx + W) % W;
            p.y = (p.y + p.vy + H) % H;
            ctx.fillStyle = p.gold
                ? `rgba(212,175,55,${(p.a * 0.65).toFixed(2)})`
                : `rgba(255,255,255,${(p.a * 0.4).toFixed(2)})`;
            const s = p.r * 2;
            ctx.fillRect(p.x, p.y, s, s);
        }
    }

    document.addEventListener('visibilitychange', () => {
        if (!document.hidden && !rafId) {
            rafId = requestAnimationFrame(draw);
        }
    });

    init();
    rafId = requestAnimationFrame(draw);
    window.addEventListener('resize', resize);
}

/* ── TOASTS LOGIC ── */
function dismissToast(el) {
    el.classList.add('hiding');
    el.addEventListener('animationend', () => { el.remove(); });
}

window.dismissToast = dismissToast; // Expose to global if inline onclick is used

function initToasts() {
    setTimeout(() => {
        document.querySelectorAll('.toast-msg').forEach((el, i) => {
            setTimeout(() => { dismissToast(el); }, i * 300);
        });
    }, 5000);
}

/* ── THEMES LOGIC ── */
window.setTheme = function(themeName) {
    // Save to localStorage
    if (themeName) {
        localStorage.setItem('sdm_theme', themeName);
        document.documentElement.setAttribute('data-theme', themeName);
    } else {
        localStorage.removeItem('sdm_theme');
        document.documentElement.removeAttribute('data-theme');
    }
    
    // Update active state on buttons if they exist
    updateThemeUI(themeName);
};

function updateThemeUI(themeName) {
    const currentTheme = themeName !== undefined ? themeName : (localStorage.getItem('sdm_theme') || '');
    const buttons = document.querySelectorAll('.theme-btn');
    
    buttons.forEach(btn => {
        if (btn.getAttribute('data-theme-id') === currentTheme) {
            btn.classList.add('ring-2', 'ring-white');
            btn.classList.remove('opacity-70');
        } else {
            btn.classList.remove('ring-2', 'ring-white');
            btn.classList.add('opacity-70');
        }
    });
}

// Initialize Theme UI on load
document.addEventListener("DOMContentLoaded", function () {
    updateThemeUI();
    
    // Check Notification Permission on load if logged in (or we could trigger this via button)
    if ("Notification" in window && Notification.permission !== "granted" && Notification.permission !== "denied") {
        // Optionnel : On peut afficher un custom toast demandant d'activer les notifications
        console.log("Notifications can be enabled.");
    }
});

// ── WEB PUSH NOTIFICATIONS ──
window.requestNotificationPermission = function() {
    if (!("Notification" in window)) {
        alert("Ce navigateur ne supporte pas les notifications desktop.");
        return;
    }
    
    Notification.requestPermission().then(function (permission) {
        if (permission === "granted") {
            console.log("Notification permission granted.");
            // Demander la localisation pour les prières
            updateUserLocation();
            
            navigator.serviceWorker.ready.then(function(registration) {
                // Initialiser FCM ou Web Push ici
            });
        }
    });
};

window.updateUserLocation = function() {
    if ("geolocation" in navigator) {
        navigator.geolocation.getCurrentPosition(function(position) {
            const lat = position.coords.latitude;
            const lng = position.coords.longitude;
            const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
            
            // Récupérer CSRF token
            const csrfMatch = document.cookie.match(/csrftoken=([^;]+)/);
            const csrf = csrfMatch ? csrfMatch[1] : '';
            
            fetch('/api/profil/update-location/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrf
                },
                body: JSON.stringify({ latitude: lat, longitude: lng, timezone: tz })
            }).then(res => res.json()).then(data => console.log('Location updated'))
              .catch(err => console.error('Erreur loc:', err));
        }, function(err) {
            console.log("Geolocation error:", err);
        });
    }
};

// ── AJAX FAVORIS ──
window.toggleFavoriAjax = function(event, element, removeCard = false) {
    event.preventDefault();
    if(event.stopPropagation) event.stopPropagation();

    const url = element.getAttribute('href');
    if (!url) return;
    
    // Feedback visuel immédiat (animation du bouton)
    const icon = element.querySelector('i');
    element.style.transform = 'scale(0.8)';
    setTimeout(() => { element.style.transform = ''; }, 200);

    fetch(url, {
        method: 'GET',
        headers: {
            'X-Requested-With': 'XMLHttpRequest'
        }
    })
    .then(res => res.json())
    .then(data => {
        if (data.status === 'added') {
            if (icon) {
                icon.classList.remove('fa-regular');
                icon.classList.add('fa-solid');
                icon.style.color = 'var(--gold)';
            }
        } else if (data.status === 'removed') {
            if (removeCard) {
                // Sur la page Favoris, on retire la carte
                const card = element.closest('.fav-card');
                if (card) {
                    card.style.transition = 'all 0.4s ease';
                    card.style.opacity = '0';
                    card.style.transform = 'scale(0.9)';
                    setTimeout(() => card.remove(), 400);
                }
            } else {
                // Sur les autres pages, on grise l'icône
                if (icon) {
                    icon.classList.remove('fa-solid');
                    icon.classList.add('fa-regular');
                    icon.style.color = ''; // Remet la couleur par défaut
                }
            }
        }
    })
    .catch(err => console.error('Erreur AJAX favoris:', err));
};

// ── ANIMATIONS UI FLUIDES GPU (ENTRÉE ÉTAGÉE, RIPPLE TACTILE, MAGNETIC BUTTONS, CURSOR SPOTLIGHT, SMOOTH SCROLL, CONFETTIS, BACK TO TOP) ──
(function initSdmMotion() {
    if (window.__SDM_MOTION_INIT__) return;
    window.__SDM_MOTION_INIT__ = true;

    const reducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const finePointer = window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches;

    // 0. Rejouer l'animation fluide d'entrée étagée + Scroll Reveal IntersectionObserver
    let revealObs = null;
    function setupScrollReveal() {
        const root = document.getElementById('sdm-pjax-root');
        if (!root || reducedMotion || !('IntersectionObserver' in window)) return;
        if (revealObs) revealObs.disconnect();

        const targets = root.querySelectorAll('.glass, .glass-gold, .mihrab-card, .tile-btn, .tool-tile, .tz-node, .mj-node, .app-launcher-tile');
        const vh = window.innerHeight || 800;
        revealObs = new IntersectionObserver((entries) => {
            entries.forEach((en) => {
                if (en.isIntersecting) {
                    en.target.classList.add('sdm-reveal-in');
                    revealObs.unobserve(en.target);
                }
            });
        }, { threshold: 0.08, rootMargin: '0px 0px -12px 0px' });

        targets.forEach((el) => {
            const rect = el.getBoundingClientRect();
            if (rect.top > vh * 0.92) {
                el.classList.add('sdm-reveal-ready');
                el.classList.remove('sdm-reveal-in');
                revealObs.observe(el);
            }
        });
    }

    window.sdmReplayEntranceAnimations = function() {
        const root = document.getElementById('sdm-pjax-root');
        if (!root || reducedMotion) return;
        root.classList.remove('sdm-enter-active');
        void root.offsetWidth;
        root.classList.add('sdm-enter-active');
        setupScrollReveal();
    };

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', window.sdmReplayEntranceAnimations, { once: true });
    } else {
        window.sdmReplayEntranceAnimations();
    }

    // 1. Tap Ripple Tactile Doré (Visible partout sur mobile tactile et desktop)
    if (!reducedMotion) {
        document.addEventListener('pointerdown', (e) => {
            const target = e.target && e.target.closest
                ? e.target.closest('.tap-card, .app-launcher-tile, .mag-btn, .tile-btn, .tool-tile, .hero-play-btn, .read-pill-btn, .quiz-option')
                : null;
            if (!target || target.disabled) return;
            const rect = target.getBoundingClientRect();
            if (rect.width < 12 || rect.height < 12) return;

            if (getComputedStyle(target).position === 'static') {
                target.style.position = 'relative';
            }
            target.classList.add('sdm-ripple-host');

            const size = Math.max(rect.width, rect.height) * 0.72;
            const wave = document.createElement('span');
            wave.className = 'sdm-tap-ripple';
            wave.style.width = `${size}px`;
            wave.style.height = `${size}px`;
            wave.style.left = `${(e.clientX || (rect.left + rect.width / 2)) - rect.left}px`;
            wave.style.top = `${(e.clientY || (rect.top + rect.height / 2)) - rect.top}px`;
            target.appendChild(wave);
            wave.addEventListener('animationend', () => wave.remove(), { once: true });
            setTimeout(() => { if (wave.parentNode) wave.remove(); }, 650);
        }, { passive: true });
    }

    // 2. Lanceur de confettis & emojis célébration (Victoire / Match Nul / >= 1 Point)
    window.sdmLaunchConfetti = function(mode) {
        if (reducedMotion || mode === 'zero') return;
        let layer = document.getElementById('sdm-confetti-layer');
        if (!layer) {
            layer = document.createElement('div');
            layer.id = 'sdm-confetti-layer';
            document.body.appendChild(layer);
        }
        layer.innerHTML = '';

        const palettes = {
            win: ['🏆', '✨', '🎉', '👑', '⭐', '🟡', '🟢'],
            draw: ['🤝', '⚖️', '✨', '🔥', '💫', '🟡'],
            points: ['💪', '🌱', '👏', '✨', '⭐']
        };
        const icons = palettes[mode] || palettes.points;
        const count = mode === 'win' ? 30 : (mode === 'draw' ? 20 : 14);

        for (let i = 0; i < count; i++) {
            const p = document.createElement('span');
            p.className = 'sdm-confetti-piece';
            p.textContent = icons[i % icons.length];
            p.style.left = `${Math.round(4 + Math.random() * 92)}vw`;
            p.style.fontSize = `${14 + Math.round(Math.random() * 12)}px`;
            p.style.setProperty('--fall-dur', `${(2.3 + Math.random() * 1.4).toFixed(2)}s`);
            p.style.setProperty('--fall-delay', `${(Math.random() * 0.65).toFixed(2)}s`);
            p.style.setProperty('--drift-x', `${Math.round((Math.random() - 0.5) * 90)}px`);
            p.style.setProperty('--spin-deg', `${Math.round((Math.random() - 0.5) * 720)}deg`);
            layer.appendChild(p);
        }
        setTimeout(() => { if (layer) layer.innerHTML = ''; }, 4400);
    };

    // 3. Back-to-top button (sur toutes les pages + compatible PJAX)
    let scrollTicking = false;
    function syncBackToTop() {
        scrollTicking = false;
        const btn = document.getElementById('sdm-back-to-top');
        if (!btn) return;
        const y = window.scrollY || document.documentElement.scrollTop || 0;
        btn.classList.toggle('is-visible', y > 240);
    }

    window.addEventListener('scroll', () => {
        if (!scrollTicking) {
            scrollTicking = true;
            requestAnimationFrame(syncBackToTop);
        }
    }, { passive: true });

    document.addEventListener('click', (e) => {
        const btn = e.target && e.target.closest ? e.target.closest('#sdm-back-to-top') : null;
        if (btn) {
            e.preventDefault();
            window.scrollTo({ top: 0, behavior: reducedMotion ? 'auto' : 'smooth' });
        }
    });

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', syncBackToTop, { once: true });
    } else {
        syncBackToTop();
    }

    // 4. Cursor Spotlight & Magnetic Buttons (Desktop / Pointer)
    if (!reducedMotion && finePointer) {
        let pendingEvt = null;
        let rafPending = false;
        let activeMagnet = null;

        document.addEventListener('pointermove', (e) => {
            pendingEvt = e;
            if (!rafPending) {
                rafPending = true;
                requestAnimationFrame(() => {
                    rafPending = false;
                    const ev = pendingEvt;
                    if (!ev || !ev.target || !ev.target.closest) return;

                    const card = ev.target.closest('.glass, .glass-gold, .mihrab-card, .tile-btn, .tool-tile, .item-card, .app-launcher-tile');
                    if (card) {
                        const rect = card.getBoundingClientRect();
                        if (rect.width > 0 && rect.height > 0) {
                            card.style.setProperty('--spot-x', `${Math.round(ev.clientX - rect.left)}px`);
                            card.style.setProperty('--spot-y', `${Math.round(ev.clientY - rect.top)}px`);
                        }
                    }

                    const mag = ev.target.closest('.mag-btn, .hero-play-btn, .read-pill-btn, .search-btn');
                    if (activeMagnet && activeMagnet !== mag) {
                        activeMagnet.style.transform = '';
                        activeMagnet = null;
                    }
                    if (mag) {
                        const r = mag.getBoundingClientRect();
                        if (r.width > 0 && r.height > 0 && r.width < 320) {
                            const dx = ((ev.clientX - (r.left + r.width / 2)) / (r.width / 2)) * 6;
                            const dy = ((ev.clientY - (r.top + r.height / 2)) / (r.height / 2)) * 5;
                            mag.style.transform = `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0) scale(1.03)`;
                            activeMagnet = mag;
                        }
                    }
                });
            }
        }, { passive: true });

        document.addEventListener('pointerout', (e) => {
            if (activeMagnet && e.target && e.target.closest && e.target.closest('.mag-btn, .hero-play-btn, .read-pill-btn, .search-btn') === activeMagnet) {
                if (!e.relatedTarget || !activeMagnet.contains(e.relatedTarget)) {
                    activeMagnet.style.transform = '';
                    activeMagnet = null;
                }
            }
        }, { passive: true });
    }
})();
