import React, { useState } from 'react';

const GITHUB_REPO_URL = 'https://github.com/sachdeva-aarushi/GitIntel';

const NAV_ITEMS = [
    { label: 'Features', target: 'section-features' },
    { label: 'How It Works', target: 'section-howitworks' },
    { label: 'AI Layer', target: 'section-ai' },
    { label: 'Preview', target: 'section-dashboard' },
];

function HomeNavbar() {
    const [menuOpen, setMenuOpen] = useState(false);

    const scrollToSection = (id) => {
        setMenuOpen(false);
        const el = document.getElementById(id);
        if (el) {
            el.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
    };

    const handleAnalyzeClick = () => {
        scrollToSection('section-hero');
        setTimeout(() => {
            const input = document.querySelector('#section-hero .hero-input');
            if (input) input.focus();
        }, 350);
    };

    return (
        <header className="home-navbar-wrapper">
            <nav className="home-navbar" aria-label="Primary navigation">
                <button
                    type="button"
                    className="home-navbar-brand"
                    onClick={() => scrollToSection('section-hero')}
                >
                    <img src="/logo.png" alt="GitIntel logo" className="home-navbar-logo-img" />
                    <span>GitIntel</span>
                </button>

                <div className="home-navbar-links">
                    {NAV_ITEMS.map((item) => (
                        <button
                            key={item.target}
                            type="button"
                            className="home-nav-link"
                            onClick={() => scrollToSection(item.target)}
                        >
                            {item.label}
                        </button>
                    ))}
                    <a
                        href={GITHUB_REPO_URL}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="home-nav-link home-nav-github"
                    >
                        GitHub
                    </a>
                </div>

                <div className="home-navbar-actions">
                    <button
                        type="button"
                        className="home-nav-cta"
                        onClick={handleAnalyzeClick}
                    >
                        Analyze Repo
                    </button>
                    <button
                        type="button"
                        className="home-nav-toggle"
                        aria-label="Toggle navigation menu"
                        aria-expanded={menuOpen}
                        onClick={() => setMenuOpen((prev) => !prev)}
                    >
                        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
                            {menuOpen ? (
                                <>
                                    <line x1="18" y1="6" x2="6" y2="18" />
                                    <line x1="6" y1="6" x2="18" y2="18" />
                                </>
                            ) : (
                                <>
                                    <line x1="3" y1="7" x2="21" y2="7" />
                                    <line x1="3" y1="12" x2="21" y2="12" />
                                    <line x1="3" y1="17" x2="21" y2="17" />
                                </>
                            )}
                        </svg>
                    </button>
                </div>
            </nav>

            {menuOpen && (
                <div className="home-mobile-menu">
                    {NAV_ITEMS.map((item) => (
                        <button
                            key={item.target}
                            type="button"
                            className="home-mobile-link"
                            onClick={() => scrollToSection(item.target)}
                        >
                            {item.label}
                        </button>
                    ))}
                    <a
                        href={GITHUB_REPO_URL}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="home-mobile-link"
                        onClick={() => setMenuOpen(false)}
                    >
                        GitHub Repository
                    </a>
                    <button
                        type="button"
                        className="home-nav-cta home-mobile-cta"
                        onClick={handleAnalyzeClick}
                    >
                        Analyze Repo
                    </button>
                </div>
            )}
        </header>
    );
}

export default HomeNavbar;
