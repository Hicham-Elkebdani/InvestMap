// Photographies sectorielles Unsplash. Les images locales restent disponibles hors ligne.
const photographs = {
  smartdrop: 'https://images.unsplash.com/photo-1692369584496-3216a88f94c1?auto=format&fit=crop&w=1600&q=85',
  atlas_solar: 'https://images.unsplash.com/photo-1674606071893-2a9023075f70?auto=format&fit=crop&w=1600&q=85',
  argantrace: 'https://images.unsplash.com/photo-1578324822886-6ae9eeb731f6?auto=format&fit=crop&w=1600&q=85',
  coldchain: 'https://images.unsplash.com/photo-1681514583222-0579e6835666?auto=format&fit=crop&w=1600&q=85',
  atlaspay: 'https://images.unsplash.com/photo-1746201175390-3e02c20b890b?auto=format&fit=crop&w=1600&q=85',
};

export function projectImage(project) {
  if (project?.image_url?.includes('/storage/v1/object/sign/project-images/')) return project.image_url;
  if (project?.image_url?.startsWith('/api/projects/')) return project.image_url;
  const title = (project?.title || '').toLowerCase();
  if (title.includes('smartdrop')) return photographs.smartdrop;
  if (title.includes('solar')) return photographs.atlas_solar;
  if (title.includes('argan')) return photographs.argantrace;
  if (title.includes('coldchain')) return photographs.coldchain;
  if (title.includes('atlaspay')) return photographs.atlaspay;
  if (project?.image_url && !project.image_url.startsWith('/images/projects/')) return project.image_url;
  const sector = (project?.sector || '').toLowerCase();
  if (sector.includes('solaire') || sector.includes('énergie')) return photographs.atlas_solar;
  if (sector.includes('bio') || sector.includes('argan')) return photographs.argantrace;
  if (sector.includes('logistique')) return photographs.coldchain;
  if (sector.includes('fintech') || sector.includes('paiement')) return photographs.atlaspay;
  return photographs.smartdrop;
}

export function projectImageFallback(project) {
  return project?.image_url?.startsWith('/') ? project.image_url : '/images/projects/smartdrop.jpg';
}
