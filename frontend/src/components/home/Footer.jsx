import React from 'react';

const GITHUB_REPO_URL = 'https://github.com/sachdeva-aarushi/GitIntel';

const FOOTER_LINKS = [
    { label: 'Features', target: 'section-features' },
    { label: 'How It Works', target: 'section-howitworks' },
    { label: 'AI Layer', target: 'section-ai' },
    { label: 'Preview', target: 'section-dashboard' },
];

function Footer() {
    const scrollToSection = (id) => {
        const el = document.getElementById(id);
        if (el) {
            el.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
    };

    return (
        <footer className="footer">
            <div className="footer-inner">
                <div className="footer-brand-col">
                    <button
                        type="button"
                        className="footer-brand"
                        onClick={() => scrollToSection('section-hero')}
                    >
                        <img src="/logo.png" alt="GitIntel logo" className="footer-logo-img" />
                        <span>GitIntel</span>
                    </button>
                    <p className="footer-tagline">
                        Deterministic analytics and AI intelligence for open-source GitHub repositories.
                    </p>
                </div>

                <nav className="footer-nav" aria-label="Footer navigation">
                    <div className="footer-nav-group">
                        <span className="footer-nav-heading">Explore</span>
                        <div className="footer-links-list">
                            {FOOTER_LINKS.map((link) => (
                                <button
                                    key={link.target}
                                    type="button"
                                    className="footer-link"
                                    onClick={() => scrollToSection(link.target)}
                                >
                                    {link.label}
                                </button>
                            ))}
                        </div>
                    </div>

                    <div className="footer-nav-group">
                        <span className="footer-nav-heading">Project</span>
                        <div className="footer-links-list">
                            <a
                                href={GITHUB_REPO_URL}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="footer-link"
                            >
                                GitHub Repository
                            </a>
                            <a
                                href={`${GITHUB_REPO_URL}/issues`}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="footer-link"
                            >
                                Report an Issue
                            </a>
                        </div>
                    </div>
                </nav>
            </div>

            <div className="footer-bottom">
                <span>
                    &copy; {new Date().getFullYear()} GitIntel — GitHub Repository Intelligence Platform. All rights reserved.
                </span>
            </div>
        </footer>
    );
}

export default Footer;
