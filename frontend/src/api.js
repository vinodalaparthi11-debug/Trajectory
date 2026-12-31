const staticMode = import.meta.env.PROD && !import.meta.env.VITE_API_URL
const base = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')
const staticBase = import.meta.env.BASE_URL + 'data/'
export const sourceMode = staticMode ? 'Published snapshot' : 'Live local API'
export const cinPattern = /^[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}$/
async function get(url, fallback) {
  let response
  try { response = await fetch(url) } catch { throw new Error('Unable to reach the data source. Check your connection and try again.') }
  if (!response.ok) {
    let detail
    try { detail = (await response.json()).detail } catch {}
    throw new Error(typeof detail === 'string' ? detail : fallback || 'Unable to load company data.')
  }
  try { return await response.json() } catch { throw new Error(fallback || "Data source returned an invalid response.") }
}
export async function searchCompanies(q = '') {
  if (!staticMode) return (await get(base + '/api/companies?q=' + encodeURIComponent(q))).companies
  const {companies} = await get(staticBase + 'companies.json')
  const term = q.trim().toLowerCase()
  return companies.filter(c => [c.legal_name,c.brand_name,c.cin].some(s => s.toLowerCase().includes(term)))
}
export async function getCompany(cin) {
  const normalized = cin.trim().toUpperCase()
  if (!cinPattern.test(normalized)) throw new Error('Invalid CIN format. Enter a 21-character Indian CIN.')
  if (staticMode) {
    const {companies} = await get(staticBase + 'companies.json')
    if (!companies.some(c => c.cin === normalized)) throw new Error('Company not found in this published dataset.')
    return get(staticBase + normalized + '.json')
  }
  return get(base + '/api/company/' + normalized)
}
