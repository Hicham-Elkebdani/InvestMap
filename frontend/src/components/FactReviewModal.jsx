import React, { useState } from 'react';
import { AlertTriangle, X, Sparkles, Send } from 'lucide-react';
import { api } from '../api';

export default function FactReviewModal({ project, onClose, onRefresh }) {
  const version = project.current_version;
  const score = version?.completeness;
  const correct = (field) => {
    const key = { name: 'title', team: 'team_description' }[field] || field;
    const target = document.getElementById('edit-' + key) || document.getElementById('edit-detailed_description');
    target?.focus();
    target?.scrollIntoView({ block: 'center' });
  };
  const synthesis = version?.synthesis;
  const facts = version?.extracted_facts || {};
  const missing = version?.missing_fields || [];
  const questions = version?.clarification_questions || [];

  const [formData, setFormData] = useState({
    title: project.title,
    city: project.city || '',
    summary: version?.summary || '',
    detailed_description: version?.detailed_description || '',
    team_description: version?.team_description || '',
    target_amount_dh: version ? version.target_amount_dh : project.target_amount_dh,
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

          <section className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4 space-y-3">
            <h4 className="font-semibold text-sm text-emerald-950">Informations du dossier à vérifier</h4>
            {score && <div className="text-xs text-emerald-950">
              <strong>Complétude documentaire · {score.percent} %</strong>
              <progress className="block w-full my-2 accent-emerald-700" value={score.sourced} max={score.total}
                aria-label="Champs justifiés" />
              <p>{score.sourced} champs justifiés sur {score.total}. Les champs absents, incertains ou contradictoires sont exclus.
                Corrigez la fiche ou joignez une pièce pour actualiser les preuves.</p>
            </div>}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              {Object.entries(facts).map(([key, fact]) => (
                <details key={key} className="bg-white rounded-xl border border-emerald-100 p-3 break-words">
                  <summary className="cursor-pointer">
                    <strong>{fact.label || key}</strong>
                    {fact.status !== 'sourced' && <span className="text-amber-800"> · À confirmer</span>}
                    <p className="mt-1">{key.endsWith('_dh') ? Number(fact.value).toLocaleString('fr-FR') + ' DH' : fact.value}</p>
                  </summary>
                  {[fact, ...(fact.alternatives || [])].map((source, index) => (
                    <blockquote key={index} className="mt-2 border-l-2 border-emerald-600 pl-2 whitespace-pre-wrap">
                      {source.quote || 'Extrait à confirmer'}
                      <div className="text-emerald-800 mt-1">{source.document_name} · page {source.source_page}</div>
                    </blockquote>
                  ))}
                </details>
              ))}
            </div>
            {missing.length > 0 && <p className="text-xs text-amber-900">À vérifier · {missing.map(m => m.label).join(', ')}</p>}
          </section>

          {synthesis && <details className="bg-slate-50 rounded-xl p-4 text-xs space-y-3">
            <summary className="font-bold text-slate-800 cursor-pointer">Synthèse proposée et sources</summary>
            {Object.entries({ Résumé: { text: synthesis.summary, keys: synthesis.summary_keys }, ...synthesis.sections })
              .map(([label, row]) => <div key={label}>
                <h5 className="font-semibold">{label}</h5>
                <p className="break-words">{row.text}</p>
                {row.keys.map(key => <span className="inline-block mr-3 text-emerald-800" key={key}>
                  {facts[key].label} · {facts[key].document_name} · p. {facts[key].source_page}
                </span>)}
              </div>)}
            <button type="button" className="text-emerald-800 underline font-semibold" onClick={() => {
              if (window.confirm('Remplacer le résumé, la description et la présentation de l’équipe par cette proposition ?')) {
                setFormData({ ...formData, summary: synthesis.summary, detailed_description: synthesis.detailed_description,
                  team_description: synthesis.team_description });
              }
            }}>Utiliser cette proposition dans la fiche</button>
          </details>}

          {/* Audit & Questions if any */}
          {questions.length > 0 && (
            <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 text-xs text-amber-900">
              <span className="font-bold flex items-center gap-1.5 mb-2 text-amber-950 uppercase tracking-wider text-[11px]">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                Points d'attention relevés par l'audit automatique :
              </span>
              <ul className="list-disc list-inside space-y-1 text-amber-800">
                {questions.map((q, idx) => (
                  <li className="py-1" key={idx}>{q}{' '}
                    <button type="button" className="underline font-semibold" onClick={() => correct(missing[idx]?.field)}>
                      Corriger la fiche
                    </button>
                  </li>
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
                    id={"edit-" + key} value={formData[key]} onChange={e => setFormData({ ...formData, [key]: e.target.value })} />
                </label>
              ))}
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Montant recherché (DH)</label>
                <input
                  type="number"
                  id="edit-target_amount_dh" min="0" step="any" placeholder="Non spécifié" value={formData.target_amount_dh ?? ''}
                  onChange={(e) => setFormData({ ...formData, target_amount_dh: e.target.value === '' ? null : Number(e.target.value) })}
                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-bold text-slate-900"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Région du Maroc</label>
                <select
                  id="edit-region" value={formData.region}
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
                id="edit-detailed_description" value={formData.detailed_description}
                onChange={(e) => setFormData({ ...formData, detailed_description: e.target.value })}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl p-3 text-xs leading-relaxed text-slate-900"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Équipe fondatrice & gouvernance</label>
              <input
                type="text"
                id="edit-team_description" value={formData.team_description}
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
