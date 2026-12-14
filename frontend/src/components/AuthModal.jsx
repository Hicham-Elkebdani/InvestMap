import React, { useState, useEffect } from 'react';
import { 
  X, 
  Rocket, 
  TrendingUp, 
  ShieldCheck, 
  Check, 
  ArrowRight, 
  Mail, 
  Lock, 
  User, 
  Building, 
  Globe, 
  AlertCircle,
  Briefcase
} from 'lucide-react';
import InvestMapLogo from './InvestMapLogo';
import { api } from '../api';

export default function AuthModal({ 
  isOpen, 
  resetCode,
  initialMode = 'register', // 'register' or 'login'
  onClose, 
  onAuthSuccess 
}) {
  const [mode, setMode] = useState(initialMode);
  const [selectedRole, setSelectedRole] = useState('investisseur'); // 'investisseur' or 'porteur'
  const [step, setStep] = useState(1); // 1 = role selection, 2 = registration form (or direct login)

  // Registration Form State
  const [regData, setRegData] = useState({
    fullName: '',
    email: '',
    password: '',
    confirmPassword: '',
    isMre: true,
    countryResidence: 'France',
    organization: '',
    investmentCapacity: '500K - 2M DH',
    projectTitle: '',
    projectRegion: 'Fès-Meknès',
    projectSector: 'AgriTech',
    projectStage: 'Prototype / MVP'
  });

  // Login Form State
  const [loginEmail, setLoginEmail] = useState('');
  const [loginPassword, setLoginPassword] = useState('');

  const [allowDemo, setAllowDemo] = useState(false);
  const [notice, setNotice] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (isOpen) {
      setNotice(initialMode === 'confirmed' ? 'Adresse confirmée. Vous pouvez vous connecter.' : '');
      setLoginPassword('');
      fetch('/api/health').then(r => r.json()).then(data => setAllowDemo(data.supabase === false)).catch(() => setAllowDemo(false));
      setMode(['confirmed', 'expired'].includes(initialMode) ? 'login' : initialMode);
      setStep(1);
      setError(initialMode === 'expired' ? 'Ce lien est invalide ou expiré. Demandez un nouveau lien.' : null);
    }
  }, [isOpen, initialMode]);

  if (!isOpen) return null;

  const handleRegisterSubmit = async (e) => {
    e.preventDefault();
    if (regData.password !== regData.confirmPassword) {
      setError("Les mots de passe ne correspondent pas.");
      return;
    }
    if (regData.password.length < 6) {
      setError("Le mot de passe doit comporter au moins 6 caractères.");
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const payload = {
        email: regData.email.trim(),
        password: regData.password,
        full_name: regData.fullName.trim(),
        role: selectedRole,
        is_mre: selectedRole === 'investisseur' ? regData.isMre : false,
        country_residence: selectedRole === 'investisseur' && regData.isMre ? regData.countryResidence : 'Maroc',
        organization: regData.organization || (selectedRole === 'investisseur' ? 'Investisseur Privé' : 'Entreprise Innovante'),
        investment_capacity: selectedRole === 'investisseur' ? regData.investmentCapacity : null,
        project_title: selectedRole === 'porteur' ? regData.projectTitle : null,
        project_region: selectedRole === 'porteur' ? regData.projectRegion : null,
        project_sector: selectedRole === 'porteur' ? regData.projectSector : null
      };

      const res = await api.register(payload);
      if (res.confirmation_required) {
        setLoginEmail(payload.email);
        setMode('login');
        setNotice("Confirmez votre adresse depuis l’e-mail reçu, puis connectez-vous.");
        return;
      }
      onAuthSuccess(res.user);
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    setIsLoading(true);
    setError(null);

    try {
      const res = await api.login(loginEmail.trim(), loginPassword);
      onAuthSuccess(res.user);
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  const quickFill = (email, pwd = "pass") => {
    setLoginEmail(email);
    setLoginPassword(pwd);
  };

  return (
    <div className="fixed inset-0 bg-slate-950/75 backdrop-blur-sm z-50 flex items-center justify-center p-3 sm:p-6 overflow-y-auto">
      <div className="bg-white rounded-3xl max-w-3xl w-full overflow-hidden shadow-2xl border border-slate-200 animate-in fade-in zoom-in-95 duration-200 my-auto">
        
        {/* Top Header */}
        <div className="px-6 sm:px-8 pt-6 pb-4 flex items-center justify-between border-b border-slate-100 bg-white">
          <InvestMapLogo size="md" variant={document.documentElement.dataset.theme === 'dark' ? 'dark' : undefined} />
          <button 
            onClick={onClose}
            className="w-9 h-9 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-500 hover:text-slate-900 flex items-center justify-center transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Body */}
        <div className="p-6 sm:p-8">
          
          {/* ======================= MODE REGISTER ======================= */}
          {mode === 'register' && (
            <div>
              {/* Header Titles matching Screenshot 2 */}
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 mb-6">
                <div>
                  <h2 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight leading-tight mb-2">
                    Rejoignez l'écosystème d'investissement territorial au Maroc
                  </h2>
                  <p className="text-slate-600 text-xs sm:text-sm max-w-xl leading-relaxed">
                    Sélectionnez votre profil pour accéder aux opportunités régionales, mobiliser des financements institutionnels ou déployer des capitaux productifs dans l'économie réelle marocaine.
                  </p>
                </div>

                <div className="shrink-0 bg-emerald-50 border border-emerald-200/80 text-emerald-800 px-3 py-1.5 rounded-xl text-[11px] font-semibold flex items-center gap-1.5 self-start">
                  <ShieldCheck className="w-4 h-4 text-emerald-600" />
                  <div>
                    <span className="font-bold">Conformité CNDP</span>
                    <span className="block text-[10px] text-emerald-700">Loi 09-08 & Souveraineté Cloud</span>
                  </div>
                </div>
              </div>

              {error && (
                <div className="mb-6 bg-red-50 border border-red-200 text-red-800 p-3.5 rounded-2xl text-xs flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0 text-red-600" />
                  <span>{error}</span>
                </div>
              )}

              {/* STEP 1: Role Selection Cards (from Screenshot 2) */}
              {step === 1 && (
                <div className="space-y-6">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                    
                    {/* Card 1: Porteur de Projet */}
                    <div 
                      onClick={() => setSelectedRole('porteur')}
                      className={`rounded-2xl p-6 transition-all duration-200 cursor-pointer border-2 relative flex flex-col justify-between ${
                        selectedRole === 'porteur'
                          ? 'border-emerald-600 bg-emerald-50/20 shadow-md ring-2 ring-emerald-500/20'
                          : 'border-slate-200 hover:border-slate-300 bg-white shadow-sm'
                      }`}
                    >
                      <div>
                        <div className="flex items-center justify-between mb-4">
                          <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center shadow-sm">
                            <Rocket className="w-5 h-5" />
                          </div>
                          <span className="bg-slate-100 text-slate-700 text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-md">
                            Validation & Relecture CRI
                          </span>
                        </div>

                        <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block mb-0.5">
                          Entrepreneurs & PME
                        </span>
                        <h3 className="text-xl font-black text-slate-900 mb-2">
                          Porteur de Projet
                        </h3>
                        <p className="text-slate-600 text-xs leading-relaxed mb-4">
                          Vous portez un projet innovant, industriel, agritech ou de services implanté dans l'une des 12 régions du Royaume du Maroc.
                        </p>

                        <ul className="space-y-2 text-xs text-slate-600 mb-6">
                          <li className="flex items-start gap-2">
                            <Check className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                            <span>Dépôt simplifié de pitch deck et analyse des PDF textuels</span>
                          </li>
                          <li className="flex items-start gap-2">
                            <Check className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                            <span>Fiche de projet normalisée & indexation sectorielle automatique</span>
                          </li>
                          <li className="flex items-start gap-2">
                            <Check className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                            <span>Connexion directe aux investisseurs MRE & Business Angels certifiés</span>
                          </li>
                          <li className="flex items-start gap-2">
                            <Check className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                            <span>Accompagnement institutionnel CRI et dispositifs Tamwilcom</span>
                          </li>
                        </ul>
                      </div>

                      <div className="pt-4 border-t border-slate-100 flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <div className={`w-4 h-4 rounded-full border flex items-center justify-center ${
                            selectedRole === 'porteur' ? 'border-emerald-600 bg-emerald-600' : 'border-slate-300'
                          }`}>
                            {selectedRole === 'porteur' && <div className="w-1.5 h-1.5 rounded-full bg-white" />}
                          </div>
                          <span className="text-xs font-semibold text-slate-700">
                            {selectedRole === 'porteur' ? 'Profil sélectionné' : 'Sélectionner ce profil'}
                          </span>
                        </div>
                        <span className="text-xs font-bold text-emerald-700 flex items-center gap-1">
                          Accéder au formulaire →
                        </span>
                      </div>
                    </div>

                    {/* Card 2: Investisseur / Diaspora MRE (Highlighted) */}
                    <div 
                      onClick={() => setSelectedRole('investisseur')}
                      className={`rounded-2xl p-6 transition-all duration-200 cursor-pointer border-2 relative flex flex-col justify-between ${
                        selectedRole === 'investisseur'
                          ? 'border-amber-600 bg-amber-50/20 shadow-md ring-2 ring-amber-500/20'
                          : 'border-slate-200 hover:border-slate-300 bg-white shadow-sm'
                      }`}
                    >
                      <div>
                        <div className="flex items-center justify-between mb-4">
                          <div className="w-10 h-10 rounded-xl bg-amber-50 text-amber-700 flex items-center justify-center shadow-sm">
                            <TrendingUp className="w-5 h-5" />
                          </div>
                          <span className="bg-amber-100 text-amber-900 border border-amber-200 text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-md">
                            Accréditation Confidentielle
                          </span>
                        </div>

                        <span className="text-[10px] font-bold uppercase tracking-wider text-amber-800 block mb-0.5">
                          Capitaux Productifs & Diaspora
                        </span>
                        <h3 className="text-xl font-black text-slate-900 mb-2">
                          Investisseur / Diaspora MRE
                        </h3>
                        <p className="text-slate-600 text-xs leading-relaxed mb-4">
                          Vous résidez à l'étranger (MRE) ou au Maroc et désirez déployer des capitaux dans votre région d'origine ou d'attache.
                        </p>

                        <ul className="space-y-2 text-xs text-slate-600 mb-6">
                          <li className="flex items-start gap-2">
                            <Check className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                            <span>Accès exclusif à la Deal Room sécurisée & fiches auditées</span>
                          </li>
                          <li className="flex items-start gap-2">
                            <Check className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                            <span>Assistant IA conversationnel avec citations de sources vérifiées</span>
                          </li>
                          <li className="flex items-start gap-2">
                            <Check className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                            <span>Filtres territoriaux par province, bassin d'emploi et primes</span>
                          </li>
                          <li className="flex items-start gap-2">
                            <Check className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                            <span>Éligibilité primes de la nouvelle Charte de l'Investissement 2023</span>
                          </li>
                        </ul>
                      </div>

                      <div className="pt-4 border-t border-slate-100 flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <div className={`w-4 h-4 rounded-full border flex items-center justify-center ${
                            selectedRole === 'investisseur' ? 'border-amber-600 bg-amber-600' : 'border-slate-300'
                          }`}>
                            {selectedRole === 'investisseur' && <div className="w-1.5 h-1.5 rounded-full bg-white" />}
                          </div>
                          <span className="text-xs font-semibold text-slate-700">
                            {selectedRole === 'investisseur' ? 'Profil sélectionné' : 'Sélectionner ce profil'}
                          </span>
                        </div>
                        <span className="text-xs font-bold text-amber-700 flex items-center gap-1">
                          Accéder au formulaire →
                        </span>
                      </div>
                    </div>

                  </div>

                  {/* Continue Button */}
                  <div className="flex items-center justify-between pt-4 border-t border-slate-100">
                    <button
                      onClick={() => setMode('login')}
                      className="text-xs font-semibold text-slate-500 hover:text-slate-800"
                    >
                      Déjà membre ? Se connecter
                    </button>
                    <button
                      onClick={() => setStep(2)}
                      className="bg-[#09332E] hover:bg-[#072521] text-white font-bold text-xs sm:text-sm px-6 py-3 rounded-xl transition flex items-center gap-2 shadow-lg shadow-emerald-950/20"
                    >
                      <span>Continuer en tant que {selectedRole === 'investisseur' ? 'Investisseur' : 'Porteur'}</span>
                      <ArrowRight className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              )}

              {/* STEP 2: Dedicated Form */}
              {step === 2 && (
                <form onSubmit={handleRegisterSubmit} className="space-y-4">
                  <div className="flex items-center justify-between pb-3 border-b border-slate-100 mb-2">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold text-slate-500">Profil choisi :</span>
                      <span className="bg-emerald-100 text-emerald-800 font-bold text-xs px-2.5 py-0.5 rounded-full">
                        {selectedRole === 'investisseur' ? 'Investisseur / Diaspora MRE' : 'Porteur de Projet'}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => setStep(1)}
                      className="text-xs text-slate-500 hover:underline"
                    >
                      Changer de profil
                    </button>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-bold text-slate-700 mb-1">Nom complet</label>
                      <div className="relative">
                        <User className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                        <input
                          type="text"
                          required
                          placeholder="Ex : Karim Tazi"
                          value={regData.fullName}
                          onChange={(e) => setRegData({ ...regData, fullName: e.target.value })}
                          className="w-full bg-slate-50 border border-slate-300 rounded-xl pl-9 pr-3 py-2 text-xs text-slate-900 focus:ring-2 focus:ring-emerald-500"
                        />
                      </div>
                    </div>

                    <div>
                      <label className="block text-xs font-bold text-slate-700 mb-1">Adresse email</label>
                      <div className="relative">
                        <Mail className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                        <input
                          type="email"
                          required
                          placeholder="votre.email@domaine.com"
                          value={regData.email}
                          onChange={(e) => setRegData({ ...regData, email: e.target.value })}
                          className="w-full bg-slate-50 border border-slate-300 rounded-xl pl-9 pr-3 py-2 text-xs text-slate-900 focus:ring-2 focus:ring-emerald-500"
                        />
                      </div>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-bold text-slate-700 mb-1">Mot de passe</label>
                      <div className="relative">
                        <Lock className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                        <input
                          type="password"
                          required
                          placeholder="Au moins 6 caractères"
                          value={regData.password}
                          onChange={(e) => setRegData({ ...regData, password: e.target.value })}
                          className="w-full bg-slate-50 border border-slate-300 rounded-xl pl-9 pr-3 py-2 text-xs text-slate-900 focus:ring-2 focus:ring-emerald-500"
                        />
                      </div>
                    </div>

                    <div>
                      <label className="block text-xs font-bold text-slate-700 mb-1">Confirmer mot de passe</label>
                      <div className="relative">
                        <Lock className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                        <input
                          type="password"
                          required
                          placeholder="Répétez le mot de passe"
                          value={regData.confirmPassword}
                          onChange={(e) => setRegData({ ...regData, confirmPassword: e.target.value })}
                          className="w-full bg-slate-50 border border-slate-300 rounded-xl pl-9 pr-3 py-2 text-xs text-slate-900 focus:ring-2 focus:ring-emerald-500"
                        />
                      </div>
                    </div>
                  </div>

                  {/* Specific fields for Investor */}
                  {selectedRole === 'investisseur' && (
                    <div className="p-4 bg-amber-50/50 border border-amber-200/80 rounded-2xl space-y-4">
                      <div className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          id="isMreCheck"
                          checked={regData.isMre}
                          onChange={(e) => setRegData({ ...regData, isMre: e.target.checked })}
                          className="w-4 h-4 rounded text-amber-600 focus:ring-amber-500"
                        />
                        <label htmlFor="isMreCheck" className="text-xs font-bold text-slate-800 cursor-pointer">
                          Je réside à l'étranger (Marocains Résidant à l'Étranger - MRE)
                        </label>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                        {regData.isMre && (
                          <div>
                            <label className="block text-[11px] font-bold text-slate-700 mb-1">Pays de résidence</label>
                            <select
                              value={regData.countryResidence}
                              onChange={(e) => setRegData({ ...regData, countryResidence: e.target.value })}
                              className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-900"
                            >
                              <option value="France">France</option>
                              <option value="Belgique">Belgique</option>
                              <option value="Espagne">Espagne</option>
                              <option value="Canada">Canada</option>
                              <option value="Émirats Arabes Unis">Émirats Arabes Unis</option>
                              <option value="Pays-Bas">Pays-Bas</option>
                              <option value="États-Unis">États-Unis</option>
                              <option value="Autre">Autre</option>
                            </select>
                          </div>
                        )}

                        <div>
                          <label className="block text-[11px] font-bold text-slate-700 mb-1">Capacité d'investissement indicative</label>
                          <select
                            value={regData.investmentCapacity}
                            onChange={(e) => setRegData({ ...regData, investmentCapacity: e.target.value })}
                            className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-900"
                          >
                            <option value="100K - 500K DH">100 000 — 500 000 DH</option>
                            <option value="500K - 2M DH">500 000 — 2 000 000 DH</option>
                            <option value="2M - 10M DH">2 000 000 — 10 000 000 DH</option>
                            <option value="10M+ DH">Plus de 10 000 000 DH</option>
                          </select>
                        </div>
                      </div>

                      <div>
                        <label className="block text-[11px] font-bold text-slate-700 mb-1">Organisation / Fonds / Nom d'exercice (optionnel)</label>
                        <input
                          type="text"
                          placeholder="Ex : Atlas Diaspora Angels, Family Office..."
                          value={regData.organization}
                          onChange={(e) => setRegData({ ...regData, organization: e.target.value })}
                          className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-900"
                        />
                      </div>
                    </div>
                  )}

                  {/* Specific fields for Project Owner */}
                  {selectedRole === 'porteur' && (
                    <div className="p-4 bg-emerald-50/50 border border-emerald-200/80 rounded-2xl space-y-4">
                      <div>
                        <label className="block text-[11px] font-bold text-slate-700 mb-1">Nom du projet ou de l'entreprise</label>
                        <input
                          type="text"
                          placeholder="Ex : BioSaïss Technologies"
                          value={regData.projectTitle}
                          onChange={(e) => setRegData({ ...regData, projectTitle: e.target.value })}
                          className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-900"
                        />
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                        <div>
                          <label className="block text-[11px] font-bold text-slate-700 mb-1">Région d'implantation au Maroc</label>
                          <select
                            value={regData.projectRegion}
                            onChange={(e) => setRegData({ ...regData, projectRegion: e.target.value })}
                            className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-900"
                          >
                            <option value="Fès-Meknès">Fès-Meknès</option>
                            <option value="Casablanca-Settat">Casablanca-Settat</option>
                            <option value="Rabat-Salé-Kénitra">Rabat-Salé-Kénitra</option>
                            <option value="Souss-Massa">Souss-Massa</option>
                            <option value="Marrakech-Safi">Marrakech-Safi</option>
                            <option value="Tanger-Tétouan-Al Hoceïma">Tanger-Tétouan-Al Hoceïma</option>
                            <option value="Drâa-Tafilalet">Drâa-Tafilalet</option>
                            <option value="Oriental">Oriental</option>
                          </select>
                        </div>

                        <div>
                          <label className="block text-[11px] font-bold text-slate-700 mb-1">Secteur stratégique</label>
                          <select
                            value={regData.projectSector}
                            onChange={(e) => setRegData({ ...regData, projectSector: e.target.value })}
                            className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-900"
                          >
                            <option value="AgriTech">AgriTech / Économie de l'eau</option>
                            <option value="GreenTech">GreenTech & Bio</option>
                            <option value="Énergies Vertes">Énergies Vertes / Solaire</option>
                            <option value="Fintech">Fintech</option>
                            <option value="Logistique">Logistique & Supply Chain</option>
                            <option value="Santé">Santé & Biotech</option>
                          </select>
                        </div>
                      </div>
                    </div>
                  )}

                  <div className="pt-4 flex items-center justify-between border-t border-slate-100">
                    <button
                      type="button"
                      onClick={() => setStep(1)}
                      className="text-xs font-semibold text-slate-500 hover:text-slate-800"
                    >
                      ← Retour au choix du profil
                    </button>
                    <button
                      type="submit"
                      disabled={isLoading}
                      className="bg-[#09332E] hover:bg-[#072521] text-white font-bold text-xs sm:text-sm px-6 py-3 rounded-xl transition flex items-center gap-2 shadow-lg shadow-emerald-950/20 cursor-pointer disabled:opacity-50"
                    >
                      <span>{isLoading ? 'Création du compte...' : 'Finaliser mon inscription'}</span>
                      <ArrowRight className="w-4 h-4" />
                    </button>
                  </div>
                </form>
              )}
            </div>
          )}

          {/* ======================= MODE LOGIN ======================= */}
          {['recover', 'reset'].includes(mode) && (
            <form className="space-y-4 max-w-md mx-auto" onSubmit={async e => {
              e.preventDefault();
              setIsLoading(true);
              setError(null);
              try {
                if (mode === 'recover') {
                  await api.recover(loginEmail.trim());
                  setNotice('Si le compte existe, ouvrez le lien reçu par e-mail dans ce navigateur.');
                } else {
                  await api.resetPassword(resetCode, loginPassword);
                  setNotice('Mot de passe mis à jour. Connectez-vous avec le nouveau mot de passe.');
                }
                setMode('login');
              } catch (err) { setError(err.message); }
              finally { setLoginPassword(''); setIsLoading(false); }
            }}>
              <h2 className="text-xl font-black">{mode === 'reset' ? 'Nouveau mot de passe' : 'Retrouver mon compte'}</h2>
              {error && <p role="alert" className="text-red-700">{error}</p>}
              {mode === 'reset'
                ? <input className="w-full border rounded-xl p-3" type="password" autoComplete="new-password" minLength={8} maxLength={128} required placeholder="8 caractères minimum" value={loginPassword} onChange={e => setLoginPassword(e.target.value)} />
                : <input className="w-full border rounded-xl p-3" type="email" autoComplete="email" required placeholder="Votre e-mail" value={loginEmail} onChange={e => setLoginEmail(e.target.value)} />}
              <button className="w-full rounded-xl p-3 bg-emerald-900 text-white" disabled={isLoading}>{mode === 'reset' ? 'Enregistrer' : 'Recevoir un lien'}</button>
              <button type="button" onClick={() => { setError(null); setLoginPassword(''); setMode('login'); }}>Retour à la connexion</button>
            </form>
          )}
          {mode === 'login' && (
            <div className="max-w-md mx-auto py-2">
              <div className="text-center mb-6">
                <h2 className="text-2xl font-black text-slate-900 mb-1">Connexion à la Deal Room</h2>
                <p className="text-xs text-slate-500">Accédez à votre espace sécurisé InvestMap Maroc</p>
              </div>

              {error && (
                <div className="mb-4 bg-red-50 border border-red-200 text-red-800 p-3 rounded-xl text-xs flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0 text-red-600" />
                  <span>{error}</span>
                </div>
              )}

              {notice && <p role="status" className="mb-4 text-sm text-emerald-800">{notice}</p>}
              <form onSubmit={handleLoginSubmit} className="space-y-4">
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">Adresse email</label>
                  <div className="relative">
                    <Mail className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                    <input
                      type="email"
                      required
                      placeholder="votre.email@domaine.com"
                      value={loginEmail}
                      onChange={(e) => setLoginEmail(e.target.value)}
                      className="w-full bg-slate-50 border border-slate-300 rounded-xl pl-9 pr-3 py-2.5 text-xs text-slate-900 focus:ring-2 focus:ring-emerald-500"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">Mot de passe</label>
                  <div className="relative">
                    <Lock className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                    <input
                      type="password"
                      placeholder="Votre mot de passe"
                      value={loginPassword}
                      onChange={(e) => setLoginPassword(e.target.value)}
                      className="w-full bg-slate-50 border border-slate-300 rounded-xl pl-9 pr-3 py-2.5 text-xs text-slate-900 focus:ring-2 focus:ring-emerald-500"
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={isLoading}
                  className="w-full bg-[#09332E] hover:bg-[#072521] text-white font-bold text-xs py-3 rounded-xl transition shadow-md shadow-emerald-950/20 cursor-pointer disabled:opacity-50"
                >
                  {isLoading ? 'Connexion en cours...' : 'Se connecter'}
                </button>
              </form>

              {!allowDemo && <button className="mt-3 text-sm text-emerald-800" onClick={() => { setError(null); setLoginPassword(''); setMode('recover'); }}>Mot de passe oublié ?</button>}
              {allowDemo && (
              <div className="mt-6 pt-6 border-t border-slate-100">
                <span className="text-[11px] font-bold text-slate-400 uppercase tracking-wider block mb-2 text-center">
                  Comptes de test pré-configurés
                </span>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  <button
                    type="button"
                    onClick={() => quickFill('investisseur@investmap.ma')}
                    className="p-2 rounded-xl border border-amber-200 bg-amber-50/60 hover:bg-amber-100 text-[11px] text-amber-900 font-semibold text-center transition"
                  >
                    Karim Tazi
                    <span className="block text-[9px] text-amber-700 font-normal">Investisseur MRE</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => quickFill('porteur@investmap.ma')}
                    className="p-2 rounded-xl border border-emerald-200 bg-emerald-50/60 hover:bg-emerald-100 text-[11px] text-emerald-900 font-semibold text-center transition"
                  >
                    Amine El Fassi
                    <span className="block text-[9px] text-emerald-700 font-normal">Porteur SmartDrop</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => quickFill('admin@investmap.ma')}
                    className="p-2 rounded-xl border border-purple-200 bg-purple-50/60 hover:bg-purple-100 text-[11px] text-purple-900 font-semibold text-center transition"
                  >
                    Sofia Benjelloun
                    <span className="block text-[9px] text-purple-700 font-normal">Admin InvestMap</span>
                  </button>
                </div>
              </div>

              )}
              <div className="mt-6 text-center">
                <button
                  onClick={() => {
                    setMode('register');
                    setStep(1);
                  }}
                  className="text-xs font-semibold text-emerald-700 hover:underline"
                >
                  Nouveau sur InvestMap ? Créer un compte gratuitement →
                </button>
              </div>
            </div>
          )}

        </div>
      </div>
    </div>
  );
}
