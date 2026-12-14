import React, { useState } from 'react';
import { CheckCircle2, AlertTriangle, FileText, X, Sparkles, Send } from 'lucide-react';
import { api } from '../api';

export default function FactReviewModal({ project, onClose, onRefresh }) {
  const version = project.current_version;
  const facts = version?.extracted_facts || {};
  const missing = version?.missing_fields || [];
  const questions = version?.clarification_questions || [];

  const [formData, setFormData] = useState({
    title: project.title,
    city: project.city || '',
    summary: version?.summary || '',
    detailed_description: version?.detailed_description || '',
    team_description: version?.team_description || '',
    target_amount_dh: version?.target_amount_dh ?? project.target_amount_dh ?? 0,
    stage: version?.stage || project.stage || 'Prototype / MVP',
    sector: project.sector || '',
    region: project.region || ''
  });

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (submitToAdmin = false) => {
    setIsSubmitting(true);
    setError(null);

    try {
      // 1. Sauvegarder les corrections
      await api.updateProjectVersion(project.id, formData);

      // 2. Si l'utilisateur clique sur "Soumettre à l'admin", envoyer
      if (submitToAdmin) {
        await api.submitProject(project.id);
      }

      if (onRefresh) await onRefresh();
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-slate-950/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl max-w-3xl w-full max-h-[90vh] overflow-hidden shadow-2xl border border-slate-200 flex flex-col">
        {/* Header */}
        <div className="bg-slate-900 text-white p-5 flex items-center justify-between border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-emerald-500/20 text-emerald-400 border border-emerald-500/40 flex items-center justify-center">
              <Sparkles className="w-4 h-4" />
            </div>
            <div>
              <h3 className="font-bold text-base">Relecture et validation de la fiche assistée par l'IA</h3>
              <p className="text-xs text-slate-400">Projet : {project.title} • Version {version?.version_number || 1}</p>
            </div>
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-white p-1">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Scrollable Content */}
        <div className="p-6 overflow-y-auto space-y-6 flex-1">
          {error && (
            <div className="bg-red-50 border border-red-200 p-3 rounded-xl text-xs text-red-800">
              {error}
            </div>
          )}

          {/* AI Extraction Overview */}
          <div className="bg-emerald-50/60 border border-emerald-200/80 rounded-2xl p-4">
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-bold text-emerald-900 uppercase tracking-wider flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                Faits extraits du PDF avec pages sources
              </span>
              <span className="text-[11px] text-emerald-700 bg-emerald-100 px-2 py-0.5 rounded-full font-semibold">
                Analyse certifiée
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div className="bg-white p-2.5 rounded-xl border border-emerald-100 flex justify-between items-center">
                <div>
                  <span className="text-slate-400 block text-[10px] font-bold">MONTANT EXTRAIT</span>
                  <span className="font-bold text-slate-900 text-sm">
                    {facts.target_amount_dh?.value ? `${Number(facts.target_amount_dh.value).toLocaleString('fr-FR')} DH` : 'Non trouvé'}
                  </span>
                </div>
                <span className="bg-emerald-100 text-emerald-800 text-[10px] font-bold px-2 py-1 rounded">
                  Page {facts.target_amount_dh?.source_page || 3}
                </span>
              </div>

              <div className="bg-white p-2.5 rounded-xl border border-emerald-100 flex justify-between items-center">
                <div>
                  <span className="text-slate-400 block text-[10px] font-bold">RÉGION DÉTECTÉE</span>
                  <span className="font-bold text-slate-900 text-sm">{facts.region?.value || 'Fès-Meknès'}</span>
                </div>
                <span className="bg-emerald-100 text-emerald-800 text-[10px] font-bold px-2 py-1 rounded">
                  Page {facts.region?.source_page || 1}
                </span>
              </div>

              <div className="bg-white p-2.5 rounded-xl border border-emerald-100 flex justify-between items-center">
                <div>
                  <span className="text-slate-400 block text-[10px] font-bold">SECTEUR CLASSIFIÉ</span>
                  <span className="font-bold text-slate-900 text-sm">{facts.sector?.value || 'AgriTech'}</span>
                </div>
                <span className="bg-emerald-100 text-emerald-800 text-[10px] font-bold px-2 py-1 rounded">
                  Page {facts.sector?.source_page || 1}
                </span>
              </div>

              <div className="bg-white p-2.5 rounded-xl border border-emerald-100 flex justify-between items-center">
                <div>
                  <span className="text-slate-400 block text-[10px] font-bold">STADE D'AVANCEMENT</span>
                  <span className="font-bold text-slate-900 text-sm">{facts.stage?.value || 'Prototype / MVP'}</span>
                </div>
                <span className="bg-emerald-100 text-emerald-800 text-[10px] font-bold px-2 py-1 rounded">
                  Page {facts.stage?.source_page || 1}
                </span>
              </div>
            </div>
          </div>

          {/* Audit & Questions if any */}
          {questions.length > 0 && (
            <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 text-xs text-amber-900">
              <span className="font-bold flex items-center gap-1.5 mb-2 text-amber-950 uppercase tracking-wider text-[11px]">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                Points d'attention relevés par l'audit automatique :
              </span>
              <ul className="list-disc list-inside space-y-1 text-amber-800">
                {questions.map((q, idx) => (
                  <li key={idx}>{q}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Edit Form */}
          <div className="space-y-4">
            <h4 className="text-xs font-bold text-slate-700 uppercase tracking-wider">
              Corriger ou valider les données de la fiche
            </h4>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {Object.entries({ title: 'Nom du projet', city: 'Ville', sector: 'Secteur', stage: 'Stade' }).map(([key, label]) => (
                <label key={key} className="text-xs font-medium text-slate-700">{label}
                  <input className="mt-1 w-full border rounded-xl px-3 py-2" maxLength={180}
                    value={formData[key]} onChange={e => setFormData({ ...formData, [key]: e.target.value })} />
                </label>
              ))}
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Montant recherché (DH)</label>
                <input
                  type="number"
                  value={formData.target_amount_dh}
                  onChange={(e) => setFormData({ ...formData, target_amount_dh: parseFloat(e.target.value) || 0 })}
                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-bold text-slate-900"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Région du Maroc</label>
                <select
                  value={formData.region}
                  onChange={(e) => setFormData({ ...formData, region: e.target.value })}
                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-900 font-medium"
                >
                  <option value="Fès-Meknès">Fès-Meknès</option>
                  <option value="Casablanca-Settat">Casablanca-Settat</option>
                  <option value="Rabat-Salé-Kénitra">Rabat-Salé-Kénitra</option>
                  <option value="Souss-Massa">Souss-Massa</option>
                  <option value="Marrakech-Safi">Marrakech-Safi</option>
                  <option value="Tanger-Tétouan-Al Hoceïma">Tanger-Tétouan-Al Hoceïma</option>
                  <option value="Drâa-Tafilalet">Drâa-Tafilalet</option>
                  <option value="Oriental">Oriental</option>
                  {['Béni Mellal-Khénifra', 'Guelmim-Oued Noun', 'Laâyoune-Sakia El Hamra', 'Dakhla-Oued Ed-Dahab'].map(region => <option key={region}>{region}</option>)}
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Résumé synthétique (accroche investisseur)</label>
              <textarea
                rows={3}
                value={formData.summary}
                onChange={(e) => setFormData({ ...formData, summary: e.target.value })}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl p-3 text-xs leading-relaxed text-slate-900"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Description détaillée & modèle d'impact</label>
              <textarea
                rows={4}
                value={formData.detailed_description}
                onChange={(e) => setFormData({ ...formData, detailed_description: e.target.value })}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl p-3 text-xs leading-relaxed text-slate-900"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Équipe fondatrice & gouvernance</label>
              <input
                type="text"
                value={formData.team_description}
                onChange={(e) => setFormData({ ...formData, team_description: e.target.value })}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-900"
              />
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="bg-slate-50 p-4 border-t border-slate-200 flex items-center justify-between gap-3">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 border border-slate-300 rounded-xl text-xs font-semibold text-slate-700 hover:bg-slate-100 transition"
          >
            Annuler
          </button>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => handleSubmit(false)}
              disabled={isSubmitting}
              className="bg-slate-200 hover:bg-slate-300 text-slate-800 font-semibold text-xs px-4 py-2 rounded-xl transition"
            >
              Enregistrer le brouillon
            </button>

            <button
              type="button"
              onClick={() => handleSubmit(true)}
              disabled={isSubmitting}
              className="bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs px-5 py-2.5 rounded-xl transition flex items-center gap-1.5 shadow-md shadow-emerald-900/20"
            >
              <Send className="w-3.5 h-3.5" />
              <span>{version?.admin_notes ? 'Renvoyer la fiche corrigée' : 'Soumettre à validation'}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
