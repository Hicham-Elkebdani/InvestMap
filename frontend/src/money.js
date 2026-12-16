export function formatDirhams(amount) {
  if (!amount && amount !== 0) return 'Non spécifié';
  return `${Math.round(amount).toLocaleString('fr-FR')} DH`;
}
