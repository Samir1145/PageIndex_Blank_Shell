// ============================================
// PAGEINDEX — ENTERPRISE WEBSITE INTERACTIVITY
// ============================================

document.addEventListener('DOMContentLoaded', () => {
    initTabSwitching();
    initCompTabs();
    initSmoothScroll();
    initScrollAnimations();
    initMobileMenu();
    initHeaderScroll();
    initNavHighlight();
});

/**
 * Tab switching for features section
 */
function initTabSwitching() {
    const tabButtons = document.querySelectorAll('.tab-btn');
    tabButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const tabName = btn.getAttribute('data-tab');
            
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
            
            btn.classList.add('active');
            const panel = document.getElementById(`${tabName}-tab`);
            if (panel) panel.classList.add('active');
        });
    });
}

/**
 * Competitive analysis category tabs
 */
function initCompTabs() {
    const tabs = document.querySelectorAll('.comp-tab');
    const panelMap = {
        legal: 'comp-legal',
        docai: 'comp-docai',
        ibc: 'comp-ibc',
        builders: 'comp-builders'
    };
    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const key = tab.getAttribute('data-comp-tab');
            tabs.forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.comp-panel').forEach(p => p.classList.remove('active'));
            tab.classList.add('active');
            const panel = document.getElementById(panelMap[key]);
            if (panel) panel.classList.add('active');
        });
    });
}

/**
 * Smooth scroll for anchor links
 */
function initSmoothScroll() {
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function(e) {
            const href = this.getAttribute('href');
            if (href === '#' || href === '#top') {
                e.preventDefault();
                window.scrollTo({ top: 0, behavior: 'smooth' });
                return;
            }
            const target = document.querySelector(href);
            if (target) {
                e.preventDefault();
                const headerOffset = 80;
                const elementPosition = target.getBoundingClientRect().top;
                const offsetPosition = elementPosition + window.pageYOffset - headerOffset;
                window.scrollTo({ top: offsetPosition, behavior: 'smooth' });
                
                // Close mobile menu if open
                document.querySelector('.nav-menu')?.classList.remove('open');
            }
        });
    });
}

/**
 * Scroll-triggered animations (AOS-like)
 */
function initScrollAnimations() {
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('aos-visible');
                observer.unobserve(entry.target);
            }
        });
    }, {
        threshold: 0.1,
        rootMargin: '0px 0px -60px 0px'
    });

    document.querySelectorAll('[data-aos]').forEach(el => observer.observe(el));
}

/**
 * Mobile hamburger menu
 */
function initMobileMenu() {
    const hamburger = document.getElementById('hamburger');
    const navMenu = document.querySelector('.nav-menu');
    
    if (hamburger && navMenu) {
        hamburger.addEventListener('click', () => {
            navMenu.classList.toggle('open');
            hamburger.classList.toggle('active');
        });
    }
}

/**
 * Header background on scroll
 */
function initHeaderScroll() {
    const header = document.querySelector('.header');
    if (!header) return;
    
    let ticking = false;
    window.addEventListener('scroll', () => {
        if (!ticking) {
            window.requestAnimationFrame(() => {
                if (window.scrollY > 20) {
                    header.classList.add('scrolled');
                } else {
                    header.classList.remove('scrolled');
                }
                ticking = false;
            });
            ticking = true;
        }
    });
}

/**
 * Navigation highlight on scroll
 */
function initNavHighlight() {
    const sections = document.querySelectorAll('section[id]');
    const navLinks = document.querySelectorAll('.nav-menu a');
    
    if (!sections.length || !navLinks.length) return;
    
    let ticking = false;
    window.addEventListener('scroll', () => {
        if (!ticking) {
            window.requestAnimationFrame(() => {
                let current = '';
                sections.forEach(section => {
                    const sectionTop = section.offsetTop - 200;
                    if (scrollY >= sectionTop) {
                        current = section.getAttribute('id');
                    }
                });
                
                navLinks.forEach(link => {
                    link.classList.remove('active');
                    if (link.getAttribute('href') === `#${current}`) {
                        link.classList.add('active');
                    }
                });
                ticking = false;
            });
            ticking = true;
        }
    });
}

/**
 * Toast notification system
 */
function showNotification(message) {
    const notification = document.createElement('div');
    notification.style.cssText = `
        position: fixed;
        bottom: 24px;
        right: 24px;
        background: rgba(24, 24, 27, 0.95);
        backdrop-filter: blur(20px);
        color: #fafafa;
        padding: 16px 24px;
        border-radius: 12px;
        border: 1px solid rgba(255,255,255,0.1);
        box-shadow: 0 12px 40px rgba(0,0,0,0.5);
        z-index: 10000;
        font-size: 14px;
        font-family: 'Inter', sans-serif;
        animation: slideIn 0.4s cubic-bezier(0.4, 0, 0.2, 1);
        max-width: 360px;
    `;
    notification.textContent = message;
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.style.animation = 'slideOut 0.3s ease';
        setTimeout(() => notification.remove(), 300);
    }, 3000);
}

// Inject notification animations
const animStyle = document.createElement('style');
animStyle.textContent = `
    @keyframes slideIn {
        from { transform: translateX(120%); opacity: 0; }
        to { transform: translateX(0); opacity: 1; }
    }
    @keyframes slideOut {
        from { transform: translateX(0); opacity: 1; }
        to { transform: translateX(120%); opacity: 0; }
    }
    .header.scrolled {
        background: rgba(9, 9, 11, 0.95);
        border-bottom-color: rgba(255,255,255,0.08);
    }
    .hamburger.active span:nth-child(1) { transform: rotate(45deg) translate(4px, 4px); }
    .hamburger.active span:nth-child(2) { opacity: 0; }
    .hamburger.active span:nth-child(3) { transform: rotate(-45deg) translate(4px, -4px); }
`;
document.head.appendChild(animStyle);

/**
 * Button click handlers
 */
document.querySelectorAll('.btn-primary, .btn-ghost').forEach(btn => {
    btn.addEventListener('click', function(e) {
        const text = this.textContent.trim();
        if (text.includes('Install')) {
            e.preventDefault();
            showNotification('📥 Installing domain...');
        } else if (text.includes('Start Free Trial')) {
            showNotification('🚀 Starting your 30-day free trial...');
        } else if (text.includes('Contact Sales')) {
            showNotification('📧 Our team will reach out within 24 hours.');
        }
    });
});

console.log('✨ PageIndex Enterprise website loaded successfully!');
