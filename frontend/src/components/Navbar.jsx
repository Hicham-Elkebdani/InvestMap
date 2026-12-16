import React, { useEffect, useRef, useState } from 'react';
import { 
  Compass, 
  Film, 
  LayoutDashboard, 
  ShieldCheck, 
  User, 
  LogOut, 
  Menu, 
  X,
  ChevronDown,
  Sparkles,
  Award,
  Moon,
  Sun
} from 'lucide-react';
import Notifications from './Notifications';
import InvestMapLogo from './InvestMapLogo';

export default function Navbar({ 
  currentView, 
  setCurrentView, 
  currentUser, 
  onLogout,
  onOpenAuth 
}) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [userDropdownOpen, setUserDropdownOpen] = useState(false);
  const userMenuRef = useRef(null);
  const [theme, setTheme] = useState(() => localStorage.getItem('investmap-theme') || 'dark');
  const userRole = currentUser?.role === 'investisseur' ? 'Investisseur' : currentUser?.role === 'admin' ? 'Administrateur' : 'Porteur de projet';

  useEffect(() => {
    if (!userDropdownOpen) return;
    const closeOnOutsideClick = (event) => {
      if (!userMenuRef.current?.contains(event.target)) setUserDropdownOpen(false);
    };
    const closeOnEscape = (event) => {
      if (event.key === 'Escape') setUserDropdownOpen(false);
    };
    document.addEventListener('pointerdown', closeOnOutsideClick);
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('pointerdown', closeOnOutsideClick);
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, [userDropdownOpen]);
  const toggleTheme = () => {
    const next = theme === 'dark' ? 'light' : 'dark';
    setTheme(next);
    localStorage.setItem('investmap-theme', next);
    document.documentElement.dataset.theme = next;
  };

  return (
    <header className="sticky top-0 z-40 bg-white border-b border-slate-200/80 shadow-xs">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-20 flex items-center justify-between">
        
        {/* Left: Official Brand Logo */}
        <div 
          onClick={() => setCurrentView('home')} 
          className="cursor-pointer group flex items-center"
        >
          <InvestMapLogo size="md" variant={theme === 'dark' ? 'dark' : undefined} />
        </div>

        {/* Center: Desktop Navigation Links */}
        <nav className="hidden xl:flex items-center gap-1.5">
          <button
            onClick={() => setCurrentView('catalogue')}
            className={`px-4 py-2 rounded-xl text-xs font-bold transition flex items-center gap-2 cursor-pointer ${
              currentView === 'catalogue'
                ? 'bg-emerald-50 text-emerald-800 border border-emerald-200/80'
                : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
            }`}
          >
            <Compass className="w-4 h-4 text-emerald-600" />
            <span>Opportunités Régionales</span>
          </button>

          <button
            onClick={() => setCurrentView('reels')}
            className={`px-4 py-2 rounded-xl text-xs font-bold transition flex items-center gap-2 cursor-pointer ${
              currentView === 'reels'
                ? 'bg-emerald-50 text-emerald-800 border border-emerald-200/80'
                : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
            }`}
          >
            <Film className="w-4 h-4 text-emerald-600" />
            <span>Pitchs Reels</span>
            <span className="bg-amber-100 text-amber-900 text-[10px] px-1.5 py-0.2 rounded-full font-extrabold">60s</span>
          </button>

          {currentUser && <button className="px-3 py-2 text-xs font-bold text-emerald-700" onClick={() => setCurrentView('selection')}>Ma sélection</button>}
          {/* Porteur Dashboard link */}
          {currentUser?.role === 'porteur' && (
            <button
              onClick={() => setCurrentView('porteur')}
              className={`px-4 py-2 rounded-xl text-xs font-bold transition flex items-center gap-2 cursor-pointer ${
                currentView === 'porteur'
                  ? 'bg-emerald-50 text-emerald-800 border border-emerald-200/80'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
              }`}
            >
              <LayoutDashboard className="w-4 h-4 text-emerald-600" />
              <span>Mon Espace Porteur</span>
            </button>
          )}

          {/* Admin Dashboard link */}
          {currentUser?.role === 'admin' && (
            <button
              onClick={() => setCurrentView('admin')}
              className={`px-4 py-2 rounded-xl text-xs font-bold transition flex items-center gap-2 cursor-pointer ${
                currentView === 'admin'
                  ? 'bg-purple-50 text-purple-800 border border-purple-200/80'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
              }`}
            >
              <ShieldCheck className="w-4 h-4 text-purple-600" />
              <span>Administration</span>
            </button>
          )}
        </nav>

        {currentUser && <Notifications key={currentUser.id} navigate={setCurrentView} />}
        {/* Right: Authentication & User Actions */}
        <div className="hidden xl:flex items-center gap-3">
          <button onClick={toggleTheme} className="theme-toggle" aria-label={theme === 'dark' ? 'Activer le mode clair' : 'Activer le mode sombre'} title={theme === 'dark' ? 'Mode clair' : 'Mode sombre'}>{theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}</button>
          {currentUser ? (
            <div className="relative" ref={userMenuRef}>
              <button
                type="button"
                onClick={() => setUserDropdownOpen((open) => !open)}
                className="profile-trigger"
                aria-label={`Menu du profil de ${currentUser.full_name || 'l’utilisateur'}`}
                aria-expanded={userDropdownOpen}
                aria-controls={userDropdownOpen ? 'user-profile-menu' : undefined}
              >
                <span className="profile-avatar" aria-hidden="true"><img src={currentUser.avatar || "/profile-avatar.svg"} alt="" /></span>
                <span className="profile-copy">
                  <span className="profile-name">
                    {currentUser.full_name || 'Mon profil'}
                  </span>
                  <span className="profile-subline">
                    <span className="profile-role">{userRole}</span>
                    {currentUser.is_mre && (
                      <span className="profile-mre">MRE</span>
                    )}
                  </span>
                </span>
                <ChevronDown className={`profile-chevron ${userDropdownOpen ? 'is-open' : ''}`} aria-hidden="true" />
              </button>

              {/* User Dropdown */}
              {userDropdownOpen && (
                <div id="user-profile-menu" className="profile-menu animate-in fade-in zoom-in-95">
                  <div className="px-4 py-2.5 border-b border-slate-100">
                    <p className="text-xs font-bold text-slate-900">{currentUser.full_name}</p>
                    <p className="text-[11px] text-slate-400 truncate">{currentUser.email}</p>
                    <span className="inline-block mt-1 text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200">
                      {currentUser.organization || userRole}
                    </span>
                  </div>

                  <button className="w-full flex gap-2 px-4 py-3 text-xs font-bold hover:bg-slate-50" onClick={() => { setCurrentView('profile'); setUserDropdownOpen(false); }}>
                    <User size={16} /> Mon profil
                  </button>
                  {currentUser.role === 'porteur' && (
                    <button
                      onClick={() => {
                        setCurrentView('porteur');
                        setUserDropdownOpen(false);
                      }}
                      className="w-full text-left px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 flex items-center gap-2 cursor-pointer"
                    >
                      <LayoutDashboard className="w-4 h-4 text-emerald-600" />
                      <span>Tableau de bord porteur</span>
                    </button>
                  )}

                  {currentUser.role === 'admin' && (
                    <button
                      onClick={() => {
                        setCurrentView('admin');
                        setUserDropdownOpen(false);
                      }}
                      className="w-full text-left px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 flex items-center gap-2 cursor-pointer"
                    >
                      <ShieldCheck className="w-4 h-4 text-purple-600" />
                      <span>Panneau d'administration</span>
                    </button>
                  )}

                  <button
                    onClick={() => {
                      setCurrentView('catalogue');
                      setUserDropdownOpen(false);
                    }}
                    className="w-full text-left px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 flex items-center gap-2 cursor-pointer"
                  >
                    <Compass className="w-4 h-4 text-emerald-600" />
                    <span>Explorer les projets</span>
                  </button>

                  <div className="border-t border-slate-100 mt-1 pt-1">
                    <button
                      onClick={() => {
                        onLogout();
                        setUserDropdownOpen(false);
                      }}
                      className="w-full text-left px-4 py-2 text-xs font-semibold text-red-600 hover:bg-red-50 flex items-center gap-2 cursor-pointer"
                    >
                      <LogOut className="w-4 h-4" />
                      <span>Se déconnecter</span>
                    </button>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="flex items-center gap-2.5">
              <button
                onClick={() => onOpenAuth('login')}
                className="text-xs font-bold text-slate-700 hover:text-slate-900 px-4 py-2.5 rounded-xl hover:bg-slate-50 transition cursor-pointer"
              >
                Se connecter
              </button>
              <button
                onClick={() => onOpenAuth('register')}
                className="bg-[#09332E] hover:bg-[#072521] text-white text-xs font-bold px-5 py-2.5 rounded-xl transition shadow-md shadow-emerald-950/20 flex items-center gap-2 cursor-pointer"
              >
                <span>Créer un compte</span>
                <span className="bg-emerald-500/30 text-emerald-300 text-[10px] px-1.5 py-0.2 rounded font-extrabold">Gratuit</span>
              </button>
            </div>
          )}
        </div>

        {/* Mobile Hamburger Button */}
        <div className="xl:hidden flex items-center">
          <button onClick={toggleTheme} className="theme-toggle" aria-label={theme === 'dark' ? 'Activer le mode clair' : 'Activer le mode sombre'}>{theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}</button>
          <button 
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="p-2 rounded-xl text-slate-600 hover:text-slate-900 hover:bg-slate-100"
          >
            {mobileMenuOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
          </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="xl:hidden bg-white border-b border-slate-200 px-4 pt-3 pb-6 space-y-2">
          <button
            onClick={() => { setCurrentView('catalogue'); setMobileMenuOpen(false); }}
            className="w-full text-left px-3 py-2.5 rounded-xl text-xs font-bold text-slate-800 hover:bg-slate-50 flex items-center gap-2.5"
          >
            <Compass className="w-4 h-4 text-emerald-600" />
            <span>Opportunités Régionales</span>
          </button>

          <button
            onClick={() => { setCurrentView('reels'); setMobileMenuOpen(false); }}
            className="w-full text-left px-3 py-2.5 rounded-xl text-xs font-bold text-slate-800 hover:bg-slate-50 flex items-center gap-2.5"
          >
            <Film className="w-4 h-4 text-emerald-600" />
            <span>Pitchs Reels (60s)</span>
          </button>

          {currentUser?.role === 'porteur' && (
            <button
              onClick={() => { setCurrentView('porteur'); setMobileMenuOpen(false); }}
              className="w-full text-left px-3 py-2.5 rounded-xl text-xs font-bold text-emerald-800 bg-emerald-50 flex items-center gap-2.5"
            >
              <LayoutDashboard className="w-4 h-4 text-emerald-600" />
              <span>Mon Espace Porteur</span>
            </button>
          )}

          {currentUser?.role === 'admin' && (
            <button
              onClick={() => { setCurrentView('admin'); setMobileMenuOpen(false); }}
              className="w-full text-left px-3 py-2.5 rounded-xl text-xs font-bold text-purple-800 bg-purple-50 flex items-center gap-2.5"
            >
              <ShieldCheck className="w-4 h-4 text-purple-600" />
              <span>Administration</span>
            </button>
          )}

          <div className="pt-4 border-t border-slate-100">
            {currentUser ? (
              <div className="space-y-2">
                <button className="w-full text-left px-3 py-2 font-bold" onClick={() => { setCurrentView('selection'); setMobileMenuOpen(false); }}>Ma sélection</button>
                <button className="w-full text-left px-3 py-2 font-bold" onClick={() => { setCurrentView('profile'); setMobileMenuOpen(false); }}>Mon profil</button>
                <div className="mobile-profile-card">
                  <span className="profile-avatar" aria-hidden="true"><img src={currentUser.avatar || "/profile-avatar.svg"} alt="" /></span>
                  <div className="min-w-0">
                    <p className="profile-name">{currentUser.full_name || 'Mon profil'}</p>
                    <p className="profile-role">{userRole}{currentUser.is_mre ? ' · MRE' : ''}</p>
                    <p className="text-[11px] text-slate-500 truncate">{currentUser.email}</p>
                  </div>
                </div>
                <button
                  onClick={() => { onLogout(); setMobileMenuOpen(false); }}
                  className="w-full text-left px-3 py-2 text-xs font-bold text-red-600"
                >
                  Se déconnecter
                </button>
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-2 pt-2">
                <button
                  onClick={() => { onOpenAuth('login'); setMobileMenuOpen(false); }}
                  className="w-full py-2.5 text-center text-xs font-bold border border-slate-300 rounded-xl"
                >
                  Se connecter
                </button>
                <button
                  onClick={() => { onOpenAuth('register'); setMobileMenuOpen(false); }}
                  className="w-full py-2.5 text-center text-xs font-bold bg-[#09332E] text-white rounded-xl"
                >
                  S'inscrire
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
