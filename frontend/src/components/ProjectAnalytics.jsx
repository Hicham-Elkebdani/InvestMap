import React from 'react';
import { BarChart3, FileCheck2, Info, TrendingUp } from 'lucide-react';
import { formatDirhams } from './ProjectCard';

const factLabels = {
  name: 'Projet', activity: 'Activité', sector: 'Secteur', region: 'Région',
  team: 'Équipe', stage: 'Stade', target_amount_dh: 'Financement recherché',
};

function shortName(title) {
  return title.length > 17 ? `${title.slice(0, 16)}…` : title;
}

function niceMaximum(value) {
  if (value <= 0) return 1000000;
  const unit = 10 ** Math.floor(Math.log10(value / 3));
  const step = [1, 2, 5, 10].map(multiplier => multiplier * unit).find(candidate => value / candidate <= 5) || 10 * unit;
  return Math.ceil(value / step) * step;
}

export default function ProjectAnalytics({ project, projects = [] }) {
  const amount = Number(project.target_amount_dh) || 0;
  const comparable = projects
    .filter(item => item.status === 'published' && Number(item.target_amount_dh) > 0)
    .map(item => ({ ...item, amount: Number(item.target_amount_dh) }));
  if (amount > 0 && !comparable.some(item => item.id === project.id)) {
    comparable.push({ ...project, amount });
  }
  comparable.sort((a, b) => a.amount - b.amount || a.title.localeCompare(b.title, 'fr'));

  const total = comparable.reduce((sum, item) => sum + item.amount, 0);
  const middle = Math.floor(comparable.length / 2);
  const median = comparable.length
    ? comparable.length % 2 ? comparable[middle].amount : (comparable[middle - 1].amount + comparable[middle].amount) / 2
    : 0;
  const share = total > 0 ? amount / total * 100 : 0;
  const difference = median > 0 ? amount - median : 0;
  const facts = Object.entries(project.current_version?.extracted_facts || {})
    .filter(([, item]) => item && item.value !== undefined && item.value !== null && item.value !== '');
  const missing = project.current_version?.missing_fields || [];

  const sectorTotals = Object.entries(comparable.reduce((groups, item) => {
    const key = item.sector || 'Autre secteur';
    groups[key] = (groups[key] || 0) + item.amount;
    return groups;
  }, {})).sort((a, b) => b[1] - a[1]);

  const width = Math.max(700, comparable.length * 125);
  const left = 90;
  const right = width - 36;
  const top = 30;
  const bottom = 204;
  const ceiling = niceMaximum(Math.max(...comparable.map(item => item.amount), 0));
  const x = index => comparable.length < 2 ? (left + right) / 2 : left + index * (right - left) / (comparable.length - 1);
  const y = value => bottom - (value / ceiling) * (bottom - top);
  const points = comparable.map((item, index) => ({ ...item, x: x(index), y: y(item.amount) }));
  const line = points.map((point, index) => `${index ? 'L' : 'M'} ${point.x} ${point.y}`).join(' ');
  const area = points.length > 1 ? `${line} L ${points.at(-1).x} ${bottom} L ${points[0].x} ${bottom} Z` : '';

  return (
    <section className="project-analytics" aria-label="Analyse du projet">
      <div className="analytics-heading">
        <div><span className="section-kicker">ANALYSE DU PROJET</span><h2>Chiffres clés et positionnement</h2><p>Montants issus des fiches projet disponibles, exprimés en dirhams marocains.</p></div>
        <span className="analytics-data-badge"><FileCheck2 size={16} /> {comparable.length} projet{comparable.length > 1 ? 's' : ''} comparé{comparable.length > 1 ? 's' : ''}</span>
      </div>

      <div className="analytics-kpis">
        <article><span>Financement recherché</span><strong>{formatDirhams(amount)}</strong><small>Montant déclaré pour ce projet</small></article>
        <article><span>Médiane du catalogue</span><strong>{comparable.length ? formatDirhams(median) : '—'}</strong><small>Projets comparés avec montant connu</small></article>
        <article><span>Écart à la médiane</span><strong>{comparable.length ? `${difference > 0 ? '+' : ''}${formatDirhams(difference)}` : '—'}</strong><small>Différence entre les besoins affichés</small></article>
        <article><span>Part du financement total</span><strong>{total ? `${share.toLocaleString('fr-FR', { maximumFractionDigits: 1 })} %` : '—'}</strong><small>Sur les projets comparés</small></article>
      </div>

      <div className="analytics-chart-grid">
        <div className="analytics-chart-card">
          <div className="analytics-card-heading"><span><TrendingUp size={18} /> Courbe des financements recherchés</span><small>Projets classés par montant croissant</small></div>
          {points.length ? <div className="analytics-chart-scroll"><svg className="analytics-line-chart" viewBox={`0 0 ${width} 270`} role="img" aria-label="Courbe comparative des montants recherchés par projet en DH" style={{ minWidth: width }}>
            <defs><linearGradient id="funding-area" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor="#21be87" stopOpacity=".27" /><stop offset="100%" stopColor="#21be87" stopOpacity="0" /></linearGradient></defs>
            {[0, ceiling / 2, ceiling].map((value, index) => <g key={index}><line x1={left} x2={right} y1={y(value)} y2={y(value)} className="analytics-grid-line" /><text x={left - 13} y={y(value) + 4} textAnchor="end" className="analytics-axis-text">{Math.round(value / 1000).toLocaleString('fr-FR')} k DH</text></g>)}
            {area && <path d={area} fill="url(#funding-area)" />}
            {line && <path d={line} className="analytics-curve" />}
            {points.map(point => <g key={point.id}><circle cx={point.x} cy={point.y} r={point.id === project.id ? 10 : 7} className={point.id === project.id ? 'analytics-point selected' : 'analytics-point'}><title>{point.title} : {formatDirhams(point.amount)}</title></circle><text x={point.x} y={bottom + 26} textAnchor="middle" className={point.id === project.id ? 'analytics-axis-text selected' : 'analytics-axis-text'}>{shortName(point.title)}</text></g>)}
          </svg></div> : <p className="analytics-empty">Aucun montant comparable disponible.</p>}
          <div className="analytics-legend"><span><i /> Projet consulté</span><span><i /> Autres projets</span></div>
        </div>

        <div className="analytics-chart-card">
          <div className="analytics-card-heading"><span><BarChart3 size={18} /> Répartition par secteur</span><small>Somme des montants recherchés</small></div>
          <div className="analytics-sector-list">{sectorTotals.map(([sector, sectorAmount]) => <div key={sector} className={sector === project.sector ? 'analytics-sector active' : 'analytics-sector'}><div><span>{sector}</span><strong>{formatDirhams(sectorAmount)}</strong></div><div className="analytics-sector-track"><span style={{ width: `${total ? sectorAmount / total * 100 : 0}%` }} /></div></div>)}</div>
          {!sectorTotals.length && <p className="analytics-empty">Aucune donnée sectorielle disponible.</p>}
          <p className="analytics-chart-note"><Info size={14} /> Ces graphiques comparent des besoins de financement déclarés.</p>
        </div>
      </div>

      <div className="analytics-detail-grid">
        <article><span>STADE</span><strong>{project.stage || 'Non renseigné'}</strong><small>État de développement déclaré</small></article>
        <article><span>RÉGION</span><strong>{project.region || 'Non renseignée'}</strong><small>{project.city || 'Implantation régionale'}</small></article>
        <article><span>DOSSIER</span><strong>{project.document ? (project.document.page_count ? `${project.document.page_count} pages` : 'Pages non renseignées') : 'Non disponible'}</strong><small>{project.document ? `Version ${project.current_version?.version_number || 1}` : 'Aucun document associé'}</small></article>
        <article><span>FIABILITÉ</span><strong>{project.reliability_score || 'Non communiquée'}</strong><small>Indice affiché dans la fiche</small></article>
      </div>

      {facts.length > 0 && <div className="analytics-facts"><div className="analytics-card-heading"><span><FileCheck2 size={18} /> Informations extraites du dossier</span><small>{facts.length} information{facts.length > 1 ? 's' : ''} sourcée{facts.length > 1 ? 's' : ''}</small></div><div className="analytics-facts-grid">{facts.map(([key, fact]) => <div key={key}><span>{fact.label || factLabels[key] || key.replaceAll('_', ' ')}</span><strong>{key.endsWith('_dh') ? formatDirhams(Number(fact.value)) : String(fact.value)}</strong>{fact.source_page && <small>{fact.document_name} · Page {fact.source_page}{fact.status === 'uncertain' && ' · À confirmer'}</small>}</div>)}</div>{missing.length > 0 && <p className="analytics-missing">Champs à compléter : {missing.join(', ')}</p>}</div>}
    </section>
  );
}
