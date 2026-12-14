import React, { useState, useEffect } from 'react';
import { RequestAccess, ManageAccess } from './components/Access';
import Profile from './components/Profile';
import Navbar from './components/Navbar';
import ProjectCard, { formatDirhams } from './components/ProjectCard';
import FeaturedHeroCard from './components/FeaturedHeroCard';
import FilterBar from './components/FilterBar';
import AuthModal from './components/AuthModal';
import InvestMapLogo from './components/InvestMapLogo';
import ReelViewer from './components/ReelViewer';
import AssistantChat from './components/AssistantChat';
import HomePage from './components/HomePage';
import ProjectAnalytics from './components/ProjectAnalytics';
import { projectImage, projectImageFallback } from './projectImages';
import ContactModal from './components/ContactModal';
import ProjectActions from './components/ProjectActions';
import FactReviewModal from './components/FactReviewModal';
import { api, downloadProof, getStoredToken } from './api';
import { 
  Compass, 
  Film, 
  PlusCircle, 
  FileUp, 
  CheckCircle2, 
  Clock, 
  AlertCircle, 
  ArrowRight, 
  ArrowLeft,
  MapPin, 
  Tag, 
  TrendingUp, 
  Users, 
  ShieldCheck, 
  Bot, 
  Sparkles,
  Download,
  Mail,
  FileText,
  ExternalLink,
  Award,
  Layers,
  ChevronRight,
  Lock,
  X,
  Building,
  Check
} from 'lucide-react';

export default function App() {
  const [currentView, setCurrentView] = useState('home'); // 'home', 'catalogue', 'project_detail', 'reels', 'porteur', 'admin'
  const [currentUser, setCurrentUser] = useState(null);
  const [projects, setProjects] = useState([]);
  const [allProjects, setAllProjects] = useState([]);
  const [totalProjects, setTotalProjects] = useState(0);
  const [selectedProject, setSelectedProject] = useState(null);
  const [reels, setReels] = useState([]);
  const [filters, setFilters] = useState({ region: '', sector: '', stage: '', min_amount: '', max_amount: '' });
  const [contactModalOpen, setContactModalOpen] = useState(false);
  const [factReviewModalOpen, setFactReviewModalOpen] = useState(false);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authModalMode, setAuthModalMode] = useState('register'); // 'register' or 'login'
  const [chatOpen, setChatOpen] = useState(false);
  const [uploadingReelProjId, setUploadingReelProjId] = useState(null);
  const [isLoading, setIsLoading] = useState(false);

  const [resetCode, setResetCode] = useState('');
  useEffect(() => {
    const query = new URLSearchParams(location.search);
    const hash = new URLSearchParams(location.hash.slice(1));
    if (query.has('code') || hash.has('error') || hash.has('access_token')) {
      history.replaceState(null, '', location.pathname);
      setResetCode(query.get('code') || '');
      handleOpenAuth(query.has('code') ? 'reset' : hash.has('error') ? 'expired' : 'confirmed');
    }
    const clear = () => location.reload();
    const sync = e => {
      if (e.key === 'investmap_token' && (!e.newValue || !e.oldValue)) clear();
    };
    window.addEventListener('session-ended', clear);
    window.addEventListener('storage', sync);
    return () => {
      window.removeEventListener('session-ended', clear);
      window.removeEventListener('storage', sync);
    };
  }, []);

  // Restore an existing session; guests can open the login form explicitly.
  useEffect(() => {
    const token = getStoredToken();
    if (token) {
      api.getMe()
        .then(user => {
          setCurrentUser(user);
          if (user.landing) setCurrentView(user.landing);
        })
        .catch(err => console.warn(err.message));
    }
    loadProjects();
    loadReels();
    api.getProjects({}).then(data => { setAllProjects(data); setTotalProjects(data.length); }).catch(() => {});
  }, []);

  const loadProjects = async (filterParams = filters) => {
    setIsLoading(true);
    try {
      const data = await api.getProjects(filterParams);
      setProjects(data);
      if (selectedProject) {
        const updated = data.find(p => p.id === selectedProject.id);
        if (updated) setSelectedProject(updated);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setIsLoading(false);
    }
  };

  const loadReels = async () => {
    try {
      const data = await api.getReelsFeed(filters);
      setReels(data);
    } catch (e) {
      console.error(e);
    }
  };

  const handleOpenAuth = (mode = 'register') => {
    setAuthModalMode(mode);
    setAuthModalOpen(true);
  };

  const handleAuthSuccess = (user) => {
    setCurrentUser(user);
    setAuthModalOpen(false);
    loadProjects();
    loadReels();
    api.getProjects({}).then(data => { setAllProjects(data); setTotalProjects(data.length); }).catch(() => {});
    if (user.landing) {
      setCurrentView(user.landing);
    } else if (user.role === 'porteur') {
      setCurrentView('porteur');
    } else if (user.role === 'admin') {
      setCurrentView('admin');
    } else {
      setCurrentView('catalogue');
    }
  };

  const handleLogout = async () => {
    try {
      await api.logout();
      location.reload();
    } catch (err) {
      alert(err.message);
    }
  };

  const handleSelectProject = async (projOrId) => {
    const id = typeof projOrId === 'string' ? projOrId : projOrId.id;
    try {
      const full = await api.getProject(id);
      setSelectedProject(full);
      setCurrentView('project_detail');
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (e) {
      alert(e.message);
    }
  };

  const handleAskIAFromCard = async (project) => {
    await handleSelectProject(project);
    setChatOpen(true);
  };

  const handleContactFromCard = (project) => {
    if (!currentUser) {
      handleOpenAuth('login');
      return;
    }
    setSelectedProject(project);
    setContactModalOpen(true);
  };

  // Find featured flagship project (SmartDrop or first published)
  const smartDropProject = projects.find(p => p.title.toLowerCase().includes('smartdrop')) || projects[0];
  const otherProjects = smartDropProject 
    ? projects.filter(p => p.id !== smartDropProject.id) 
    : projects;

  // ==========================================
  // VUE 2 : CATALOGUE (MATCHING SCREENSHOT 1)
  // ==========================================
  const renderCatalogue = () => (
    <div className="py-8 space-y-8">
      {/* 1. Filter Bar matching Screenshot 1 */}
      <FilterBar
        filters={filters}
        onFilterChange={(newFilters) => {
          setFilters(newFilters);
          loadProjects(newFilters);
        }}
        onReset={() => {
          const cleared = { region: '', sector: '', stage: '', min_amount: '', max_amount: '' };
          setFilters(cleared);
          loadProjects(cleared);
        }}
      />

      {/* 2. Flagship Hero Card matching Screenshot 1 (SmartDrop) */}
      {smartDropProject && (!filters.region || filters.region === smartDropProject.region) && (
        <FeaturedHeroCard
          project={smartDropProject}
          onSelect={handleSelectProject}
          onAskIA={handleAskIAFromCard}
          onContact={handleContactFromCard}
        />
      )}

      {/* 3. Section Title matching Screenshot 1: "Autres Opportunités Régionales Labellisées" */}
      <div className="space-y-4 pt-2">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-slate-200">
          <div>
            <h2 className="text-xl sm:text-2xl font-black text-slate-900">
              Autres Opportunités Régionales Labellisées
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Dossiers conformes à la Charte Nationale de l'Investissement et aux priorités territoriales.
            </p>
          </div>

          <div className="flex items-center gap-1.5 text-xs text-slate-500 bg-slate-100 px-3 py-1.5 rounded-full font-medium">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
              <span>{projects.length} projet{projects.length > 1 ? 's' : ''} affiché{projects.length > 1 ? 's' : ''} · {totalProjects} au total</span>
          </div>
        </div>

        {/* 4. Grid of other opportunities */}
        {otherProjects.length === 0 ? (
          <div className="bg-white rounded-3xl border border-slate-200 p-12 text-center space-y-3">
            <p className="text-slate-600 text-sm font-semibold">Aucun autre projet ne correspond aux critères filtrés.</p>
            <button
              onClick={() => {
                const cleared = { region: '', sector: '', stage: '', min_amount: '', max_amount: '' };
                setFilters(cleared);
                loadProjects(cleared);
              }}
              className="text-xs text-emerald-700 font-bold underline"
            >
              Afficher tous les projets
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {otherProjects.map((project) => (
              <ProjectCard
                key={project.id}
                project={project}
                onSelect={handleSelectProject}
                onWatchReel={() => setCurrentView('reels')}
                onAskIA={handleAskIAFromCard}
                onContact={handleContactFromCard}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );

  // ==========================================
  // VUE 3 : FICHE PROJET DÉTAILLÉE
  // ==========================================
  const renderProjectDetail = () => {
    if (!selectedProject) return null;
    const version = selectedProject.current_version;

    return (
      <div className="py-8 space-y-8">
        <button
          onClick={() => setCurrentView('catalogue')}
          className="text-xs text-slate-600 hover:text-slate-900 font-bold flex items-center gap-1.5 cursor-pointer bg-white px-3 py-2 rounded-xl border border-slate-200 shadow-2xs w-fit"
        >
          <ArrowLeft className="w-4 h-4 text-emerald-600" />
          <span>Retour au catalogue des projets</span>
        </button>

        {/* Project Header Banner with image background or card */}
        <div className="bg-white rounded-3xl border border-slate-200 overflow-hidden shadow-sm">
          <div className="relative h-64 sm:h-80 w-full overflow-hidden bg-slate-900">
              <img
                src={projectImage(selectedProject)}
                alt={selectedProject.title}
                className="w-full h-full object-cover opacity-90"
                onError={event => { event.currentTarget.onerror = null; event.currentTarget.src = projectImageFallback(selectedProject); }}
              />
              <span className="photo-note">Photo d’illustration</span>
              <div className="absolute inset-0 bg-gradient-to-t from-slate-950 via-slate-900/60 to-transparent" />
              <div className="absolute bottom-6 left-6 right-6 text-white flex flex-wrap items-end justify-between gap-4">
                <div className="space-y-2 max-w-2xl">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="bg-emerald-600/90 backdrop-blur-xs text-white text-[11px] font-black px-3 py-1 rounded-full uppercase tracking-wider">
                      {selectedProject.sector}
                    </span>
                    <span className="bg-slate-900/80 backdrop-blur-xs text-slate-200 text-xs px-3 py-1 rounded-full font-bold flex items-center gap-1">
                      <MapPin className="w-3.5 h-3.5 text-amber-400" />
                      {selectedProject.region} {selectedProject.city ? `(${selectedProject.city})` : ''}
                    </span>
                    {selectedProject.cri_label && (
                      <span className="bg-blue-600/90 backdrop-blur-xs text-white text-xs px-3 py-1 rounded-full font-bold flex items-center gap-1">
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        {selectedProject.cri_label}
                      </span>
                    )}
                  </div>
                  <h1 className="text-2xl sm:text-4xl font-black text-white leading-tight">
                    {selectedProject.title}
                  </h1>
                </div>

                <div className="bg-white/10 backdrop-blur-md border border-white/20 p-4 rounded-2xl text-right shrink-0">
                  <span className="text-[11px] font-bold text-slate-200 uppercase tracking-wider block">
                    Besoin de Financement
                  </span>
                  <span className="text-2xl sm:text-3xl font-black text-emerald-300 block">
                    {formatDirhams(selectedProject.target_amount_dh)}
                  </span>
                </div>
              </div>
            </div>

          <div className="p-6 sm:p-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-t border-slate-100">
            <div className="space-y-1">
              <p className="text-xs text-slate-500">
                Porteur vérifié : <strong className="text-slate-800">{selectedProject.owner_name}</strong>
              </p>
              <div className="flex items-center gap-2 text-xs text-slate-600">
                <span className="bg-slate-100 px-2.5 py-0.5 rounded-md font-bold">{selectedProject.stage}</span>
                <span>•</span>
                <span>Indice de fiabilité : <strong className="text-emerald-700">{selectedProject.reliability_score || 'Non communiqué'}</strong></span>
              </div>
            </div>

            <div className="flex items-center gap-3 w-full sm:w-auto">
              {currentUser?.role === 'investisseur' ? (
                <button
                  onClick={() => setContactModalOpen(true)}
                  className="w-full sm:w-auto bg-[#F59E0B] hover:bg-[#D97706] text-slate-950 font-black text-xs sm:text-sm px-6 py-3.5 rounded-xl transition shadow-md shadow-amber-900/10 flex items-center justify-center gap-2 cursor-pointer"
                >
                  <Mail className="w-4 h-4 text-slate-900" />
                  <span>Demander une mise en relation</span>
                </button>
              ) : !currentUser ? (
                <button
                  onClick={() => handleOpenAuth('login')}
                  className="w-full sm:w-auto bg-[#F59E0B] hover:bg-[#D97706] text-slate-950 font-black text-xs sm:text-sm px-6 py-3.5 rounded-xl transition shadow-md flex items-center justify-center gap-2 cursor-pointer"
                >
                  <Lock className="w-4 h-4" />
                  <span>Se connecter pour contacter</span>
                </button>
              ) : null}
            </div>
          </div>
        </div>

        <ProjectAnalytics project={selectedProject} projects={allProjects} />

        {/* Content Layout */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          <div className="lg:col-span-8 space-y-6">
            {/* Summary */}
            <div className="bg-white rounded-3xl border border-slate-200 p-6 sm:p-7 shadow-xs space-y-4">
              <h3 className="text-base font-black text-slate-900 flex items-center gap-2">
                <FileText className="w-5 h-5 text-emerald-700" />
                <span>Synthèse & Modèle Économique</span>
              </h3>
              <p className="text-slate-700 text-sm leading-relaxed whitespace-pre-line">
                {version?.summary}
              </p>

              {version?.detailed_description && (
                <div className="pt-4 border-t border-slate-100">
                  <h4 className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">Description d'impact territorial</h4>
                  <p className="text-slate-600 text-xs sm:text-sm leading-relaxed whitespace-pre-line">
                    {version.detailed_description}
                  </p>
                </div>
              )}
            </div>

            {/* Team */}
            <div className="bg-white rounded-3xl border border-slate-200 p-6 sm:p-7 shadow-xs space-y-3">
              <h3 className="text-base font-black text-slate-900 flex items-center gap-2">
                <Users className="w-5 h-5 text-emerald-700" />
                <span>Équipe Fondatrice & Profil MRE</span>
              </h3>
              <p className="text-slate-700 text-sm leading-relaxed">
                {version?.team_description || "Équipe pluridisciplinaire d'ingénieurs et chercheurs."}
              </p>
            </div>

            {/* Reel Video */}
            {selectedProject.reel && (
              <div className="bg-white rounded-3xl border border-slate-200 p-6 sm:p-7 shadow-xs space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-base font-black text-slate-900 flex items-center gap-2">
                    <Film className="w-5 h-5 text-emerald-700" />
                    <span>{selectedProject.reel.title.startsWith('Ressource pitch') ? 'Vidéo associée au projet' : 'Pitch Vidéo Reel (60s)'}</span>
                  </h3>
                  <button
                    onClick={() => setCurrentView('reels')}
                    className="text-xs font-bold text-emerald-700 hover:text-emerald-800 cursor-pointer"
                  >
                    Ouvrir le lecteur dédié →
                  </button>
                </div>
                <div className="w-full max-w-[280px] aspect-[9/16] mx-auto rounded-2xl overflow-hidden shadow-xl border-2 border-slate-800 bg-black">
                  <video
                    src={`/api/reels/${selectedProject.reel.id}/stream`}
                    controls
                    playsInline
                    className="w-full h-full object-contain"
                  />
                </div>
              </div>
            )}

            {selectedProject.has_document && !selectedProject.is_authorized && (
              <RequestAccess project={selectedProject} user={currentUser} onRefresh={handleSelectProject}
                onProfile={() => currentUser ? setCurrentView('profile') : handleOpenAuth('login')} />
            )}
            {/* Certified Document */}
            {selectedProject.document && (
              <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-xs flex items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <div className="w-12 h-12 rounded-2xl bg-emerald-50 text-emerald-800 border border-emerald-200 flex items-center justify-center font-black text-xs">
                    PDF
                  </div>
                  <div>
                    <h5 className="font-bold text-xs sm:text-sm text-slate-900">{selectedProject.document.file_name}</h5>
                    <p className="text-[11px] text-slate-500">
                      {selectedProject.document.page_count} pages analysées avec références aux sources
                    </p>
                  </div>
                </div>

                {selectedProject.is_authorized ? (
                  <button
                    type="button"
                    onClick={async () => {
                      try {
                        window.location.assign(await api.documentLink(selectedProject.document.id));
                      } catch (error) {
                        alert(error.message);
                      }
                    }}
                    className="bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold px-4 py-2.5 rounded-xl transition flex items-center gap-1.5 shrink-0"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>Télécharger</span>
                  </button>
                ) : (
                  <span className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 px-3 py-1 rounded-lg font-bold shrink-0">
                    Accès Deal Room requis
                  </span>
                )}
              </div>
            )}
          </div>

          <div className="lg:col-span-4 sticky top-24 assistant-intro">
            <div className="assistant-intro-icon"><Bot size={23} /></div>
            <h3>Une question sur ce projet ?</h3>
            <p>Ouvrez l’assistant documentaire pour explorer le dossier et ses références.</p>
            <button onClick={() => setChatOpen(true)}>Discuter du projet <ArrowRight size={17} /></button>
          </div>
        </div>

        {contactModalOpen && (
          <ContactModal
            project={selectedProject}
            currentUser={currentUser}
            onClose={() => setContactModalOpen(false)}
            onSuccess={() => {}}
          />
        )}
      </div>
    );
  };

  // ==========================================
  // VUE 4 : TABLEAU DE BORD PORTEUR
  // ==========================================
  const [owned, setOwned] = useState([]);
  async function refreshPortfolio() {
    const [mine, catalogue] = await Promise.all([api.getProjects({ mine: true }), api.getProjects()]);
    setOwned(mine);
    setAllProjects(catalogue);
    setTotalProjects(catalogue.length);
    await Promise.all([loadProjects(), loadReels()]);
  }

  const [porteurRequests, setPorteurRequests] = useState([]);
  const [newProjectTitle, setNewProjectTitle] = useState('');
  const [newProjectRegion, setNewProjectRegion] = useState('Fès-Meknès');
  const [newProjectSector, setNewProjectSector] = useState('AgriTech');
  const [isCreatingProj, setIsCreatingProj] = useState(false);
  const [uploadingDocProjId, setUploadingDocProjId] = useState(null);

  useEffect(() => {
    if (currentUser?.role === 'porteur') {
      api.getProjects({ mine: true }).then(setOwned).catch(err => alert(err.message));
      api.getMyContactRequests().then(setPorteurRequests).catch(() => {});
    }
  }, [currentUser?.id, currentView]);

  const handleCreateNewProject = async (e) => {
    e.preventDefault();
    if (!newProjectTitle.trim()) return;
    setIsCreatingProj(true);
    try {
      const created = await api.createProject({
        title: newProjectTitle.trim(),
        region: newProjectRegion,
        sector: newProjectSector,
        target_amount_dh: 500000.0
      });
      setNewProjectTitle('');
      await refreshPortfolio();
      setSelectedProject(created);
      alert(`Projet '${created.title}' créé ! Vous pouvez maintenant y déposer votre Pitch Deck PDF.`);
    } catch (err) {
      alert(err.message);
    } finally {
      setIsCreatingProj(false);
    }
  };

  const handleFileUpload = async (projectId, file) => {
    if (!file) return;
    setUploadingDocProjId(projectId);
    try {
      await api.uploadDocument(projectId, file);
      await refreshPortfolio();
      const updated = await api.getProject(projectId);
      setSelectedProject(updated);
      setFactReviewModalOpen(true);
    } catch (err) {
      alert("Erreur lors de l'analyse du document : " + err.message);
    } finally {
      setUploadingDocProjId(null);
    }
  };

  const handleVideoUpload = async (projectId, file) => {
    if (!file) return;
    setUploadingReelProjId(projectId);
    try {
      const metadata = await new Promise((resolve, reject) => {
        const video = document.createElement('video');
        const url = URL.createObjectURL(file);
        video.preload = 'metadata';
        video.onloadedmetadata = () => {
          URL.revokeObjectURL(url);
          resolve({ duration: video.duration, width: video.videoWidth, height: video.videoHeight });
        };
        video.onerror = () => { URL.revokeObjectURL(url); reject(new Error('Fichier vidéo illisible.')); };
        video.src = url;
      });
      if (!Number.isFinite(metadata.duration) || metadata.duration > 60) throw new Error('La vidéo doit durer au maximum 60 secondes.');
      if (!metadata.width || !metadata.height || Math.abs(metadata.width / metadata.height - 9 / 16) > 0.02) {
        throw new Error('La vidéo doit être verticale au format 9:16 (par exemple 720 × 1280 pixels).');
      }
      const form = new FormData();
      form.append('project_id', projectId);
      form.append('title', file.name.replace(/\.[^.]+$/, '').replace(/[_-]/g, ' '));
      form.append('duration_seconds', String(metadata.duration));
      form.append('is_vertical', 'true');
      form.append('file', file);
      const reel = await api.uploadReel(form);
      await api.submitReel(reel.id);
      alert('Pitch vidéo envoyé pour validation. Il apparaîtra après publication par un administrateur.');
    } catch (err) {
      alert(`Impossible de déposer la vidéo : ${err.message}`);
    } finally {
      setUploadingReelProjId(null);
    }
  };

  const handleRespondRequest = async (reqId, status) => {
    const note = prompt(status === 'accepted' ? "Message d'acceptation pour l'investisseur :" : "Motif du refus :");
    if (note === null) return;
    try {
      await api.respondContactRequest(reqId, status, note);
      const updated = await api.getMyContactRequests();
      setPorteurRequests(updated);
      alert(`Demande ${status === 'accepted' ? 'acceptée' : 'refusée'} avec succès.`);
    } catch (err) {
      alert(err.message);
    }
  };

  const renderPorteurDashboard = () => (
    <div className="py-8 space-y-8">
      <div className="bg-gradient-to-r from-[#09332E] to-[#0D443D] text-white rounded-3xl p-6 sm:p-8 border border-emerald-800/60 shadow-lg">
        <h2 className="text-2xl font-black mb-2">Espace Porteur de Projet — {currentUser?.full_name}</h2>
        <p className="text-emerald-200 text-xs sm:text-sm max-w-2xl">
          Gérez votre projet, déposez votre pitch deck pour extraction IA automatique, validez la fiche structurée et répondez aux investisseurs intéressés.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        <div className="lg:col-span-5 space-y-6">
          <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-xs space-y-4">
            <h3 className="font-bold text-sm text-slate-900 uppercase tracking-wider flex items-center gap-2">
              <PlusCircle className="w-4 h-4 text-emerald-600" />
              <span>Créer un nouveau projet</span>
            </h3>

            <form onSubmit={handleCreateNewProject} className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Nom du projet</label>
                <input
                  type="text"
                  required
                  placeholder="Ex : BioSaïss, SaharaWater..."
                  value={newProjectTitle}
                  onChange={(e) => setNewProjectTitle(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-900 focus:ring-2 focus:ring-emerald-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Région</label>
                  <select
                    value={newProjectRegion}
                    onChange={(e) => setNewProjectRegion(e.target.value)}
                    className="w-full bg-slate-50 border border-slate-300 rounded-xl px-2 py-2 text-xs"
                  >
                    <option value="Fès-Meknès">Fès-Meknès</option>
                    <option value="Souss-Massa">Souss-Massa</option>
                    <option value="Casablanca-Settat">Casablanca-Settat</option>
                    <option value="Drâa-Tafilalet">Drâa-Tafilalet</option>
                    <option value="Rabat-Salé-Kénitra">Rabat-Salé-Kénitra</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Secteur</label>
                  <select
                    value={newProjectSector}
                    onChange={(e) => setNewProjectSector(e.target.value)}
                    className="w-full bg-slate-50 border border-slate-300 rounded-xl px-2 py-2 text-xs"
                  >
                    <option value="AgriTech">AgriTech</option>
                    <option value="GreenTech">GreenTech</option>
                    <option value="Fintech">Fintech</option>
                    <option value="Énergie Renouvelable">Énergie Renouvelable</option>
                  </select>
                </div>
              </div>

              <button
                type="submit"
                disabled={isCreatingProj || !newProjectTitle.trim()}
                className="w-full bg-[#09332E] hover:bg-[#072521] text-white font-bold text-xs py-2.5 rounded-xl transition cursor-pointer"
              >
                {isCreatingProj ? 'Création...' : 'Créer le projet'}
              </button>
            </form>
          </div>

          <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-xs space-y-4">
            <h3 className="font-bold text-sm text-slate-900 uppercase tracking-wider flex items-center justify-between">
              <span className="flex items-center gap-2">
                <Mail className="w-4 h-4 text-emerald-600" />
                <span>Demandes de mise en relation</span>
              </span>
              <span className="bg-emerald-100 text-emerald-800 text-[10px] px-2 py-0.5 rounded-full font-bold">
                {porteurRequests.length} reçue{porteurRequests.length > 1 ? 's' : ''}
              </span>
            </h3>

            {porteurRequests.length === 0 ? (
              <p className="text-xs text-slate-400 italic">Aucune demande reçue pour l'instant.</p>
            ) : (
              <div className="space-y-3">
                {porteurRequests.map((req) => (
                  <div key={req.id} className="bg-slate-50 border border-slate-200 rounded-xl p-3 text-xs space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-slate-900">{req.investor_name}</span>
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                        req.status === 'accepted' ? 'bg-emerald-100 text-emerald-800' :
                        req.status === 'rejected' ? 'bg-red-100 text-red-800' : 'bg-amber-100 text-amber-800'
                      }`}>
                        {req.status === 'pending' ? 'En attente' : req.status === 'accepted' ? 'Acceptée' : 'Refusée'}
                      </span>
                    </div>

                    <p className="text-slate-600 italic">« {req.message} »</p>

                    {req.status === 'pending' && (
                      <div className="pt-2 flex items-center gap-2">
                        <button
                          onClick={() => handleRespondRequest(req.id, 'accepted')}
                          className="bg-emerald-600 hover:bg-emerald-700 text-white px-3 py-1.5 rounded-lg font-bold text-[11px] cursor-pointer"
                        >
                          Accepter
                        </button>
                        <button
                          onClick={() => handleRespondRequest(req.id, 'rejected')}
                          className="bg-slate-200 hover:bg-slate-300 text-slate-700 px-3 py-1.5 rounded-lg font-semibold text-[11px] cursor-pointer"
                        >
                          Décliner
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="lg:col-span-7 space-y-4">
          <h3 className="font-bold text-sm text-slate-900 uppercase tracking-wider">
            Mes Projets Déposés
          </h3>

          {owned.map((proj) => {
            if (proj.status === 'withdrawn') return (
              <div key={proj.id} className="rounded-2xl border border-slate-200 px-6 py-4 text-sm text-slate-600">
                <strong>{proj.title}</strong> · Archivé
              </div>
            );
            const version = proj.current_version;
            const hasDoc = !!proj.document;
            const isProcessing = uploadingDocProjId === proj.id;

            return (
              <div key={proj.id} className="bg-white rounded-3xl border border-slate-200 p-6 shadow-xs space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h4 className="text-lg font-bold text-slate-900">{proj.title}</h4>
                    <span className="text-xs text-slate-500">{proj.region} • {proj.sector}</span>
                  </div>

                  <span className={`text-xs px-2.5 py-1 rounded-full font-bold border ${
                    proj.status === 'published' ? 'bg-emerald-50 text-emerald-800 border-emerald-200' :
                    proj.status === 'submitted' ? 'bg-blue-50 text-blue-800 border-blue-200' :
                    proj.status === 'changes_requested' ? 'bg-amber-50 text-amber-800 border-amber-200' :
                    'bg-slate-100 text-slate-700 border-slate-200'
                  }`}>
                    {proj.status === 'published' ? 'Publié' :
                     proj.status === 'submitted' ? 'Soumis à validation' :
                     proj.status === 'changes_requested' ? 'Corrections demandées' : 'Brouillon'}
                  </span>
                </div>

                <ProjectActions project={proj} refresh={refreshPortfolio} />
                <div className="bg-slate-50 border border-slate-200/80 rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <span className="text-xs font-bold text-slate-700 block">Dossier Business Plan / Pitch Deck</span>
                    <span className="text-[11px] text-slate-500">
                      {hasDoc ? `${proj.document.file_name} (${proj.document.page_count} pages extraites)` : 'Aucun document PDF associé'}
                    </span>
                  </div>

                  <div className="flex items-center gap-2">
                    <label className="bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold px-3.5 py-2 rounded-xl transition flex items-center gap-1.5 cursor-pointer">
                      <FileUp className="w-3.5 h-3.5 text-emerald-400" />
                      <span>{isProcessing ? 'Traitement en cours...' : hasDoc ? 'Remplacer PDF' : 'Déposer PDF'}</span>
                      <input
                        type="file"
                        accept=".pdf"
                        disabled={isProcessing}
                        onChange={(e) => handleFileUpload(proj.id, e.target.files?.[0])}
                        className="hidden"
                      />
                    </label>

                      <button
                        onClick={() => {
                          setSelectedProject(proj);
                          setFactReviewModalOpen(true);
                        }}
                        className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold px-3 py-2 rounded-xl transition cursor-pointer"
                      >
                        Modifier la fiche
                      </button>
                  </div>
                </div>

                <div className="bg-slate-50 border border-slate-200/80 rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div><span className="text-xs font-bold text-slate-700 block">Pitch vidéo</span><span className="text-[11px] text-slate-500">MP4 vertical 9:16 · 60 secondes max · 50 Mo max</span></div>
                  <label className="bg-emerald-700 hover:bg-emerald-600 text-white text-xs font-semibold px-3.5 py-2 rounded-xl transition flex items-center gap-1.5 cursor-pointer"><Film className="w-3.5 h-3.5" /><span>{uploadingReelProjId === proj.id ? 'Envoi en cours...' : 'Déposer une vidéo'}</span><input type="file" accept="video/mp4,.mp4,.mov" disabled={uploadingReelProjId === proj.id} onChange={event => handleVideoUpload(proj.id, event.target.files?.[0])} className="hidden" /></label>
                </div>

                {version?.admin_notes && (
                  <div className="bg-amber-50 border border-amber-200 p-3 rounded-xl text-xs text-amber-900">
                    <strong>Commentaire de l'administrateur :</strong> {version.admin_notes}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {factReviewModalOpen && selectedProject && (
        <FactReviewModal
          project={selectedProject}
          onClose={() => setFactReviewModalOpen(false)}
          onRefresh={refreshPortfolio}
        />
      )}
    </div>
  );

  // ==========================================
  // VUE 5 : ESPACE ADMINISTRATEUR
  // ==========================================
  const [pendingProjects, setPendingProjects] = useState([]);
  const [pendingReels, setPendingReels] = useState([]);
  const [investorsList, setInvestorsList] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);

  useEffect(() => {
    if (currentUser?.role === 'admin') {
      loadAdminData();
    }
  }, [currentUser?.role]);

  const loadAdminData = async () => {
    try {
      const p = await api.getAdminPendingProjects();
      setPendingProjects(p);
      const r = await api.getAdminPendingReels();
      setPendingReels(r);
      const inv = await api.getAdminInvestors();
      setInvestorsList(inv);
      const logs = await api.getAdminAuditLogs();
      setAuditLogs(logs);
    } catch (e) {
      console.error(e);
    }
  };

  const handleReviewProject = async (projId, decision) => {
    const notes = decision === 'request_changes' ? prompt("Précisez les corrections demandées :") : null;
    try {
      await api.reviewAdminProject(projId, decision, notes);
      await loadAdminData();
      await loadProjects();
      alert(`Décision enregistrée avec succès (${decision === 'approve' ? 'Validé & Publié' : 'Corrections demandées'}).`);
    } catch (e) {
      alert(e.message);
    }
  };

  const handleValidateInvestor = async (investor, status) => {
    const reason = prompt(status === 'validated' ? 'Motif de validation visible par le demandeur' : 'Corrections demandées au demandeur');
    if (!reason?.trim()) return;
    try {
      await api.validateAdminInvestor(investor.id, status, reason, investor.verification.revision);
      await loadAdminData();
      alert(`Profil investisseur ${status === 'validated' ? 'validé' : 'rejeté'}.`);
    } catch (e) {
      alert(e.message);
    }
  };

  const renderAdmin = () => (
    <div className="py-8 space-y-8">
      <div className="bg-[#09332E] text-white rounded-3xl p-6 sm:p-8 border border-emerald-900 shadow-lg">
        <h2 className="text-2xl font-black mb-2 flex items-center gap-2">
          <ShieldCheck className="w-6 h-6 text-emerald-400" />
          <span>Espace Administrateur InvestMap</span>
        </h2>
        <p className="text-slate-300 text-xs sm:text-sm">
          Validation des dossiers de projets, modération des Reels de pitch, habilitation KYC des investisseurs et journal d'audit.
        </p>
      </div>

      <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-xs space-y-4">
        <h3 className="font-bold text-sm text-slate-900 uppercase tracking-wider flex items-center justify-between">
          <span>Dossiers de projets à examiner ({pendingProjects.length})</span>
        </h3>

        {pendingProjects.length === 0 ? (
          <p className="text-xs text-slate-400 italic">Aucun projet en attente d'examen pour le moment.</p>
        ) : (
          <div className="space-y-4">
            {pendingProjects.map((p) => (
              <div key={p.id} className="bg-slate-50 border border-slate-200 rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <h4 className="font-bold text-slate-900 text-sm">{p.title}</h4>
                  <p className="text-xs text-slate-500 mb-1">{p.region} • {p.sector} • {formatDirhams(p.target_amount_dh)}</p>
                  <p className="text-xs text-slate-700 max-w-xl line-clamp-2">{p.current_version?.summary}</p>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <button
                    onClick={() => handleReviewProject(p.id, 'approve')}
                    className="bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs px-3.5 py-2 rounded-xl transition cursor-pointer"
                  >
                    Valider & Publier
                  </button>
                  <button
                    onClick={() => handleReviewProject(p.id, 'request_changes')}
                    className="bg-amber-600 hover:bg-amber-700 text-white font-bold text-xs px-3.5 py-2 rounded-xl transition cursor-pointer"
                  >
                    Demander correction
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-xs space-y-4">
        <ManageAccess />
        <h3 className="font-bold text-sm text-slate-900 uppercase tracking-wider">
          Validation des Profils Investisseurs
        </h3>

        <div className="divide-y divide-slate-100">
          {investorsList.map((inv) => (
            <div key={inv.id} className="py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
              <div>
                <span className="font-bold text-slate-900 block">{inv.full_name} ({inv.email})</span>
                <span className="text-slate-500">{inv.organization || 'Investisseur indépendant'} {inv.is_mre && '• MRE'}</span>
              </div>

              <div className="flex items-center gap-2">
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                  inv.investor_status === 'validated' ? 'bg-emerald-100 text-emerald-800' :
                  inv.investor_status === 'pending' ? 'bg-amber-100 text-amber-800' : 'bg-red-100 text-red-800'
                }`}>
                  {inv.investor_status === 'validated' ? 'Validé' : inv.investor_status === 'pending' ? 'En attente KYC' : 'Rejeté'}
                </span>

                {inv.verification.revision && <div className="flex gap-2 flex-wrap">
                  <button className="underline" onClick={() => downloadProof(inv.id, inv.verification.revision).catch(err => alert(err.message))}>Justificatifs PDF</button>
                  {inv.investor_status === 'pending' && <>
                    <button className="bg-emerald-800 text-white px-3 py-2 rounded-lg" onClick={() => handleValidateInvestor(inv, 'validated')}>Valider</button>
                    <button className="text-red-800 p-2" onClick={() => handleValidateInvestor(inv, 'rejected')}>Refuser</button>
                  </>}
                </div>}
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-xs space-y-3">
        <h3 className="font-bold text-sm text-slate-900 uppercase tracking-wider">
          Journal d'audit des actions administratives
        </h3>
        <div className="space-y-1.5 max-h-60 overflow-y-auto">
          {auditLogs.map((log) => (
            <div key={log.id} className="text-xs text-slate-600 flex items-center justify-between p-2 rounded hover:bg-slate-50">
              <span className="font-mono text-[11px] text-slate-400">{log.created_at?.slice(0, 19).replace('T', ' ')}</span>
              <span className="font-bold text-slate-800">{log.action}</span>
              <span className="text-slate-500">{log.entity_type} #{log.entity_id.slice(0, 8)}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex flex-col justify-between font-sans selection:bg-emerald-200 selection:text-emerald-900">
      <div>
        <Navbar
          currentView={currentView}
          setCurrentView={setCurrentView}
          currentUser={currentUser}
          onLogout={handleLogout}
          onOpenAuth={handleOpenAuth}
        />

        <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          {currentView === 'profile' && currentUser && <Profile user={currentUser} onChange={setCurrentUser} />}
          {currentView === 'home' && <HomePage projects={allProjects} totalProjects={totalProjects} reels={reels} onExplore={() => setCurrentView('catalogue')} onSelect={handleSelectProject} onReels={() => setCurrentView('reels')} onRegister={() => handleOpenAuth('register')} />}
          {currentView === 'catalogue' && renderCatalogue()}
          {currentView === 'project_detail' && renderProjectDetail()}
          {currentView === 'reels' && (
            <ReelViewer
              reels={reels}
              filters={filters}
              onFilterChange={(f) => {
                setFilters(f);
                api.getReelsFeed(f).then(setReels);
              }}
              onSelectProject={handleSelectProject}
              onBack={() => setCurrentView('catalogue')}
            />
          )}
          {currentView === 'porteur' && renderPorteurDashboard()}
          {currentView === 'admin' && renderAdmin()}
        </main>
      </div>

      {/* Global Registration / Login Modal */}
      <AuthModal
        isOpen={authModalOpen}
        initialMode={authModalMode}
        resetCode={resetCode}
        onClose={() => setAuthModalOpen(false)}
        onAuthSuccess={handleAuthSuccess}
      />

      <div className="chat-dock">
        {chatOpen && <div id="investmap-chat" className="chat-popover" role="dialog" aria-label="Assistant InvestMap">
          <div className="chat-popover-top">
            <span className="chat-header-icon"><Bot size={20} aria-hidden="true" /></span>
            <span className="chat-header-copy"><strong>Assistant InvestMap</strong><small>Réponses sur les projets et leurs dossiers</small></span>
            <button className="chat-close" onClick={() => setChatOpen(false)} aria-label="Fermer l’assistant"><X size={18} /></button>
          </div>
          {selectedProject ? <AssistantChat key={selectedProject.id} project={selectedProject} currentUser={currentUser} /> : <div className="chat-project-picker"><strong>Choisissez un projet</strong><p>Sélectionnez le dossier sur lequel vous souhaitez poser une question.</p><div>{projects.map(project => <button key={project.id} onClick={() => handleSelectProject(project)}><span>{project.title}</span><ArrowRight size={16} aria-hidden="true" /></button>)}</div></div>}
        </div>}
        <button className="chat-trigger" onClick={() => setChatOpen(open => !open)} aria-label={chatOpen ? 'Fermer l’assistant' : 'Ouvrir l’assistant'} aria-expanded={chatOpen} aria-controls={chatOpen ? 'investmap-chat' : undefined}>{chatOpen ? <X size={24} /> : <Bot size={26} />}</button>
      </div>

      {/* Modern Institutional Footer */}
      <footer className="bg-[#09332E] border-t border-emerald-950 text-slate-300 py-12 mt-20 text-xs">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
            <div className="space-y-4 md:col-span-2">
              <InvestMapLogo variant="dark" size="md" />
              <p className="text-slate-300 text-xs leading-relaxed max-w-sm mt-3">
                Plateforme souveraine de Deal Room territoriale connectant les porteurs de projets à fort impact des 12 régions du Maroc avec les investisseurs et la diaspora MRE.
              </p>
              <div className="flex items-center gap-2 pt-2">
                <span className="bg-emerald-900/60 border border-emerald-700/60 text-emerald-300 text-[10px] font-bold px-2.5 py-1 rounded-md">
                  Conformité CNDP Loi 09-08
                </span>
                <span className="bg-emerald-900/60 border border-emerald-700/60 text-emerald-300 text-[10px] font-bold px-2.5 py-1 rounded-md">
                  Charte de l'Investissement 2023
                </span>
              </div>
            </div>

            <div>
              <h4 className="font-bold text-white text-xs uppercase tracking-wider mb-3">Navigation</h4>
              <ul className="space-y-2 text-slate-300">
                <li>
                  <button onClick={() => setCurrentView('catalogue')} className="hover:text-emerald-400 cursor-pointer">
                    Opportunités Régionales
                  </button>
                </li>
                <li>
                  <button onClick={() => setCurrentView('reels')} className="hover:text-emerald-400 cursor-pointer">
                    Pitchs Vidéo Reels (60s)
                  </button>
                </li>
                <li>
                  <button onClick={() => handleOpenAuth('register')} className="hover:text-emerald-400 cursor-pointer">
                    Accréditation Investisseur
                  </button>
                </li>
                <li>
                  <button onClick={() => handleOpenAuth('register')} className="hover:text-emerald-400 cursor-pointer">
                    Déposer un Pitch Deck
                  </button>
                </li>
              </ul>
            </div>

            <div>
              <h4 className="font-bold text-white text-xs uppercase tracking-wider mb-3">Écosystème & Partenaires</h4>
              <ul className="space-y-2 text-slate-300">
                <li>Centres Régionaux d'Investissement (CRI)</li>
                <li>Tamwilcom — Garantie & Financement</li>
                <li>Marocains Résidant à l'Étranger (MRE)</li>
                <li>Analyse documentaire avec citations des sources</li>
              </ul>
            </div>
          </div>

          <div className="pt-8 border-t border-emerald-900/60 flex flex-col sm:flex-row items-center justify-between gap-4 text-[11px] text-slate-400">
            <p>© 2026 InvestMap Maroc. Tous droits réservés.</p>
            <p>Plateforme d'accélération territoriale conforme aux standards de sécurité et de confidentialité.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
