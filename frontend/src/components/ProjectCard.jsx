import { SaveActions } from './Selections';
import React from 'react';
import { 
  MapPin, 
  Tag, 
  TrendingUp, 
  Film, 
  MessageSquare, 
  Mail, 
  ChevronRight, 
  CheckCircle2, 
  ShieldCheck,
  Award
} from 'lucide-react';
import { projectImage, projectImageFallback } from '../projectImages';

import { formatDirhams } from '../money';
export { formatDirhams };

export default function ProjectCard({ 
  project, 
  onSelect, 
  onAskIA,
  onContact 
}) {
  const version = project.current_version;
  const hasReel = !!project.reel;

  const getSecondaryMetric = () => {
    return { label: 'Indice de fiabilité', val: project.reliability_score || 'Non communiqué' };
  };

  const secondary = getSecondaryMetric();

  return (
    <div className="bg-white rounded-3xl border border-slate-200/90 shadow-sm hover:shadow-xl transition-all duration-300 overflow-hidden flex flex-col justify-between group">
      
      {/* Top Image Container */}
      <div className="relative aspect-[16/10] overflow-hidden bg-slate-900 cursor-pointer" onClick={() => onSelect(project)}>
        <img 
          src={projectImage(project)} 
          alt={project.title}
          loading="lazy"
          className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500 ease-out"
          onError={(e) => {
            e.target.onerror = null;
            e.target.src = projectImageFallback(project);
          }}
        />

        {/* Top Badges */}
        <div className="absolute top-3 left-3 right-3 flex items-center justify-between gap-2 pointer-events-none">
          <span className="bg-white/95 backdrop-blur-md text-slate-800 text-[11px] font-bold px-2.5 py-1 rounded-lg shadow-sm flex items-center gap-1 border border-slate-200/60">
            <MapPin className="w-3 h-3 text-emerald-600" />
            <span>{project.city || project.region}</span>
          </span>

          {project.reliability_score && (
            <span className="bg-emerald-950/80 backdrop-blur-md text-emerald-300 text-[10px] font-extrabold px-2 py-1 rounded-lg border border-emerald-500/30">
              Score : {project.reliability_score}
            </span>
          )}
        </div>

        {/* Sector Tag Overlaid at Bottom Right of Image */}
        <div className="absolute bottom-3 right-3 pointer-events-none">
          <span className="bg-[#09332E]/90 backdrop-blur-md text-emerald-300 text-[11px] font-extrabold px-2.5 py-1 rounded-lg border border-emerald-500/40 shadow-sm">
            {project.sector}
          </span>
        </div>
        <span className="absolute bottom-3 left-3 bg-slate-950/70 text-white text-[9px] px-2 py-1 rounded-md pointer-events-none">Photo d’illustration</span>

        {/* Pitch Reel Indicator if Available */}
        {hasReel && (
          <div className="absolute bottom-11 left-3 pointer-events-none">
            <span className="bg-amber-500/90 backdrop-blur-md text-white text-[10px] font-bold px-2 py-0.5 rounded-lg flex items-center gap-1 shadow-sm">
              <Film className="w-3 h-3" />
              <span>Pitch 60s</span>
            </span>
          </div>
        )}
      </div>

      {/* Card Content */}
      <div className="p-5 flex-1 flex flex-col justify-between">
        <div>
          {/* Stage & CRI Label */}
          <div className="flex items-center justify-between text-[11px] text-slate-500 font-bold uppercase tracking-wider mb-2">
            <span className="text-emerald-700 flex items-center gap-1">
              <TrendingUp className="w-3.5 h-3.5" />
              {project.stage || 'MVP Validé'}
            </span>
            <span className="text-slate-400 font-medium">
              {project.cri_label || 'Fiche Conforme CRI'}
            </span>
          </div>

          {/* Title */}
          <h3 
            onClick={() => onSelect(project)}
            className="text-base font-extrabold text-slate-900 group-hover:text-emerald-700 transition leading-snug mb-2 cursor-pointer"
          >
            {project.title}
          </h3>

          {/* Summary */}
          <p className="text-slate-600 text-xs leading-relaxed line-clamp-2 mb-4">
            {version?.summary || "Dossier d'investissement certifié disponible pour les investisseurs accrédités."}
          </p>
        </div>

        <SaveActions id={project.id} />
        {/* Metrics Box */}
        <div className="pt-3 border-t border-slate-100 bg-slate-50/70 -mx-5 -mb-5 px-5 py-3.5 mt-auto">
          <div className="grid grid-cols-2 gap-3 mb-3">
            <div>
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">
                Financement Recherché
              </span>
              <span className="text-sm font-black text-slate-900 block mt-0.5">
                {formatDirhams(project.target_amount_dh)}
              </span>
            </div>

            <div className="text-right">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">
                {secondary.label}
              </span>
              <span className="text-xs font-bold text-emerald-700 block mt-0.5">
                {secondary.val}
              </span>
            </div>
          </div>

          {/* Action Buttons matching Reference Image */}
          <div className="grid grid-cols-2 gap-2 mb-2">
            <button
              onClick={() => onSelect(project)}
              className="col-span-2 w-full py-2.5 px-3 rounded-xl text-xs font-bold text-white bg-emerald-700 hover:bg-emerald-600 transition flex items-center justify-center gap-2 cursor-pointer"
            >
              <span>Voir les détails</span><ChevronRight className="w-4 h-4" />
            </button>
            <button
              onClick={() => onAskIA ? onAskIA(project) : onSelect(project)}
              className="w-full py-2 px-2 rounded-xl text-[11px] font-bold text-slate-700 hover:text-emerald-800 bg-white hover:bg-emerald-50 border border-slate-200 transition flex items-center justify-center gap-1 cursor-pointer"
            >
              <MessageSquare className="w-3.5 h-3.5 text-emerald-600" />
              <span>Assistant IA</span>
            </button>

            <button
              onClick={() => onContact ? onContact(project) : onSelect(project)}
              className="w-full py-2 px-2 rounded-xl text-[11px] font-bold text-white bg-[#09332E] hover:bg-[#072521] transition flex items-center justify-center gap-1 shadow-sm cursor-pointer"
            >
              <Mail className="w-3.5 h-3.5 text-emerald-400" />
              <span>Contacter</span>
            </button>
          </div>
        </div>
      </div>

    </div>
  );
}
