/* Réseau de paiement électronique interbancaire opéré par SATIM : établissements membres et chiffres publiés
   par SATIM sur son site (satim.dz). Les noms sont écrits en texte : aucun logo de banque n'est reproduit. */

export const NETWORK_FIGURES = [
  { key: 'net.banks', value: 18 },
  { key: 'net.cards', value: 4044598 },
  { key: 'net.atm', value: 1379 },
  { key: 'net.tpe', value: 51863 },
  { key: 'net.web', value: 516 },
]

/** short : nom d'usage ; fr / en / ar : nom complet affiché sous le nom d'usage (absent s'il est identique). */
export const MEMBERS = [
  { id: 'alsalam', short: 'Al Salam Bank', fr: 'Al Salam Bank Algeria', ar: 'مصرف السلام الجزائر' },
  { id: 'poste', short: 'Algérie Poste', fr: 'Algérie Poste', ar: 'بريد الجزائر' },
  { id: 'arab', short: 'Arab Bank', fr: 'Arab Bank Algérie', en: 'Arab Bank Algeria', ar: 'البنك العربي' },
  { id: 'abc', short: 'Bank ABC', fr: 'Bank ABC Algérie', en: 'Bank ABC Algeria', ar: 'بنك ABC الجزائر' },
  { id: 'bdl', short: 'BDL', fr: 'Banque de Développement Local', ar: 'بنك التنمية المحلية' },
  { id: 'badr', short: 'BADR', fr: 'Banque de l’Agriculture et du Développement Rural', ar: 'بنك الفلاحة والتنمية الريفية' },
  { id: 'bea', short: 'BEA', fr: 'Banque Extérieure d’Algérie', ar: 'بنك الجزائر الخارجي' },
  { id: 'bna', short: 'BNA', fr: 'Banque Nationale d’Algérie', ar: 'البنك الوطني الجزائري' },
  { id: 'bnp', short: 'BNP Paribas', fr: 'BNP Paribas El Djazaïr', ar: 'بي إن بي باريبا الجزائر' },
  { id: 'cnep', short: 'CNEP Banque', fr: 'Caisse Nationale d’Épargne et de Prévoyance', ar: 'الصندوق الوطني للتوفير والاحتياط' },
  { id: 'cpa', short: 'CPA', fr: 'Crédit Populaire d’Algérie', ar: 'القرض الشعبي الجزائري' },
  { id: 'fransa', short: 'Fransabank', fr: 'Fransabank El Djazaïr', ar: 'فرنسبنك الجزائر' },
  { id: 'agb', short: 'AGB', fr: 'Gulf Bank Algérie', en: 'Gulf Bank Algeria', ar: 'بنك الخليج الجزائر' },
  { id: 'housing', short: 'Housing Bank', fr: 'The Housing Bank Algérie', en: 'The Housing Bank Algeria', ar: 'بنك الإسكان الجزائر' },
  { id: 'natixis', short: 'Natixis', fr: 'Natixis Algérie', en: 'Natixis Algeria', ar: 'ناتيكسيس الجزائر' },
  { id: 'sga', short: 'Société Générale', fr: 'Société Générale Algérie', en: 'Société Générale Algeria', ar: 'سوسيتي جنرال الجزائر' },
  { id: 'trust', short: 'Trust Bank', fr: 'Trust Bank Algeria', ar: 'ترست بنك الجزائر' },
  { id: 'baraka', short: 'Al Baraka', fr: 'Banque Al Baraka d’Algérie', ar: 'بنك البركة الجزائري' },
]

export const memberName = (m, lang) => m[lang] || m.fr

/** Coordonnées du siège de SATIM (pied de page de satim.dz) et ses pages officielles. */
export const SATIM_CONTACT = {
  phones: ['+213 (21) 99 49 10', '+213 (21) 99 49 00'],
  fax: '+213 (21) 99 49 13',
  web: 'https://www.satim.dz/',
  email: 'satim@satim.dz',
  hr: 'recrute@satim.dz',
  social: [
    { id: 'linkedin', label: 'LinkedIn', href: 'https://dz.linkedin.com/company/satim.dz' },
    { id: 'youtube', label: 'YouTube', href: 'https://www.youtube.com/results?search_query=SATIM+Alg%C3%A9rie' },
    { id: 'facebook', label: 'Facebook', href: 'https://www.facebook.com/satim.dz/' },
  ],
}

export const telHref = (n) => `tel:${n.replace(/[^\d+]/g, '')}`
