import React, {useEffect, useRef, useState} from 'react'
import {createRoot} from 'react-dom/client'
import {searchCompanies, getCompany, sourceMode, cinPattern} from './api'
import './styles.css'

const badge = {MCA_VERIFIED:'MCA verified · simulated', REPORTED_NEWS:'Reported', ESTIMATED:'Estimated', MISSING:'Missing'}
const eventNames = {INCORPORATION:'Incorporation', LAUNCH:'Launch', FAILED_PRODUCT:'Failed product', PIVOT:'Pivot', LAYOFFS:'Layoffs', DIRECTOR_CHANGE:'Director change', FUNDING:'Funding', ACQUISITION:'Acquisition', OTHER:'Other'}
const issueNames = {REVENUE_GAP:'Missing revenue', ESTIMATED_REVENUE:'Estimated revenue', REPORTED_REVENUE:'Reported revenue', FOOTNOTE:'Accounting caveat', PROFIT_NOT_DISCLOSED:'Missing profit'}
const crore = n => n == null ? '—' : (n < 0 ? '−' : '') + '₹' + Math.abs(n).toLocaleString('en-IN',{maximumFractionDigits:3, minimumFractionDigits:0}) + ' Cr'
const inr = n => n == null ? 'Not disclosed' : (n<0?'−':'')+'₹'+Math.abs(n).toLocaleString('en-IN')
const date = s => s ? new Date(s+'T00:00:00Z').toLocaleDateString('en-IN',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'}) : 'Not available'
const badgeClass = b => b === 'MCA_VERIFIED' ? 'verified' : b === 'MISSING' ? 'missing' : 'estimated'
const Badge = ({type, children}) => <span className={'badge '+type}>{children}</span>
const sectionLink = id => document.getElementById(id)?.scrollIntoView({behavior:'smooth',block:'start'})

function FinancialChart({rows,onEvidence}) {
  const [visible,setVisible] = useState({revenue:true,profit:true})
  const plot = {left:51,right:650,top:26,bottom:212}
  const values = rows.flatMap(r => [visible.revenue?r.revenue_inr_cr:null,visible.profit?r.profit_inr_cr:null]).filter(v=>v!=null)
  const min = Math.min(0,...values), max = Math.max(0,...values)
  const spread = max-min || 1, step = 10**Math.floor(Math.log10(spread/4))
  const interval = [1,2,2.5,5,10].map(m=>m*step).find(s=>spread/s<=5)||step*10
  const lo = Math.floor(min/interval)*interval, hi = Math.max(lo+interval,Math.ceil(max/interval)*interval)
  const x = i => rows.length<2?(plot.left+plot.right)/2:plot.left+(plot.right-plot.left)*i/(rows.length-1)
  const y = n => plot.bottom-(n-lo)/(hi-lo)*(plot.bottom-plot.top)
  const ticks = Array.from({length:Math.round((hi-lo)/interval)+1},(_,i)=>lo+i*interval)
  const series = [{key:'revenue',color:'#137b71',label:'Revenue'},{key:'profit',color:'#6659b2',label:'Profit'}].filter(s=>visible[s.key])
  return <div className="chart-panel">
    <div className="chart-tools"><div><h3>Financial trajectory</h3><p>Annual revenue and profit · ₹ crore</p></div><div className="toggles">{[{key:'revenue',label:'Revenue'},{key:'profit',label:'Profit'}].map(s=><button key={s.key} className={'toggle '+(visible[s.key]?'enabled':'')} aria-pressed={visible[s.key]} onClick={()=>setVisible(v=>({...v,[s.key]:!v[s.key]}))}><i className={s.key}/>{s.label}</button>)}</div></div>
    <div className="plot"><svg viewBox="0 0 680 248" role="img" aria-label="Revenue and profit by financial year. Missing years are gaps; select a point to see its evidence.">
      {ticks.map((v,i)=><g key={i}><line x1={plot.left} y1={y(v)} x2={plot.right} y2={y(v)} className={Math.abs(v)<1e-8?'zero':'gridline'}/><text x={plot.left-9} y={y(v)+4} textAnchor="end" className="axis">{Number(v.toFixed(4))}</text></g>)}
      {rows.map((r,i)=><g key={r.fiscal_year}>{r.confidence_badge==='MISSING'&&<><rect x={x(i)-18} y={plot.top} width={36} height={plot.bottom-plot.top} fill="#e9ecea" opacity=".8" rx="5"/><text x={x(i)} y={plot.top+13} textAnchor="middle" className="gap-label">Gap</text></>}<text x={x(i)} y={plot.bottom+22} textAnchor="middle" className="axis">{r.fy_label}</text></g>)}
      {series.map(s=><g key={s.key}>{rows.map((r,i)=>{
        if (!i) return null
        const a=rows[i-1], v=a[s.key+'_inr_cr'], w=r[s.key+'_inr_cr']
        if(v==null||w==null)return null
        return <line key={i} x1={x(i-1)} y1={y(v)} x2={x(i)} y2={y(w)} stroke={s.color} strokeWidth="2.8" strokeLinecap="round" strokeDasharray={a.confidence_badge==='MCA_VERIFIED'&&r.confidence_badge==='MCA_VERIFIED'?undefined:'6 5'}/>
      })}{rows.map((r,i)=>{
        const v=r[s.key+'_inr_cr']; if(v==null)return null
        return <g key={i} className="point" tabIndex="0" role="button" aria-label={s.label+' '+r.fy_label+' '+crore(v)+', view evidence'} onClick={()=>onEvidence({kind:'financial',record:r})} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onEvidence({kind:'financial',record:r})}}}><title>{r.fy_label}: {crore(v)} · {badge[r.confidence_badge]}</title><circle cx={x(i)} cy={y(v)} r="12" fill="transparent"/><circle cx={x(i)} cy={y(v)} r="5.5" fill={r.confidence_badge==='MCA_VERIFIED'?s.color:'white'} stroke={s.color} strokeWidth="2.5"/></g>
      })}</g>)}
    </svg></div>
    <div className="chart-legend"><span><i className="solid-line"/> Simulated verified</span><span><i className="dashed-line"/> Estimated / reported</span><span><i className="gap-square"/> Missing data</span></div>
    <div className="chart-note">Select a point or a row below to inspect its source. No line is drawn across missing records.</div>
  </div>
}

function EvidenceDrawer({selection,onClose}) {
  const ref=useRef(null)
  useEffect(()=>{const d=ref.current;if(selection&&!d.open)d.showModal();else if(!selection&&d.open)d.close()},[selection])
  const r=selection?.record, financial=selection?.kind==='financial'
  return <dialog ref={ref} className="drawer" onCancel={e=>{e.preventDefault();onClose()}} onClick={e=>{if(e.target===ref.current)onClose()}} aria-labelledby="evidence-title">
    {r&&<div className="drawer-body"><div className="drawer-top"><div><span className="eyebrow">Source inspector</span><h2 id="evidence-title">{financial?r.fy_label+' financial record':r.title}</h2></div><button className="close-btn" onClick={onClose} aria-label="Close source inspector">×</button></div>
      <Badge type={financial?badgeClass(r.confidence_badge):'neutral'}>{financial?badge[r.confidence_badge]:eventNames[r.category]}</Badge>
      <dl><dt>Source ID</dt><dd>{r.source_id||'No source provided'}</dd><dt>{financial?'Evidence / filing date':'Event date'}</dt><dd>{date(financial?r.filed_on:r.event_date)}</dd>{financial&&<><dt>Financial year</dt><dd>{r.fiscal_year}</dd><dt>Revenue (normalized INR)</dt><dd>{inr(r.revenue_inr)}</dd><dt>Profit (normalized INR)</dt><dd>{inr(r.profit_inr)}</dd><dt>Profit margin</dt><dd>{r.profit_margin_pct==null?'Not available':r.profit_margin_pct+'%'}</dd></>}</dl>
      <h3>Source quotation</h3><blockquote>{r.source_quote||'There is no recorded source for this financial year. We do not fabricate citations.'}</blockquote>
      {financial&&<><h3>Footnote & handling</h3><p className="caveat">{r.footnote_caveat||'No caveat supplied in the demo record.'}</p></>}
      <p className="disclosure">Synthetic demonstration only. This is not a real MCA filing, quote or verification.</p>
    </div>}
  </dialog>
}

function Story({data}) {
  const verified=data.financials.filter(f=>f.confidence_badge==='MCA_VERIFIED'&&f.revenue_inr!=null)
  const first=verified[0],last=verified.at(-1)
  const latest=data.financials.filter(f=>f.revenue_inr!=null).at(-1)
  const failures=data.failure_tracks, pivots=data.timeline_events.filter(e=>e.category==='PIVOT')
  const lastProfit=[...verified].reverse().find(f=>f.profit_inr!=null)
  return <section className="overview" id="overview"><div className="story"><span className="eyebrow">Company in a minute</span><h2>{first&&last&&first!==last?(last.revenue_inr>first.revenue_inr?'Revenue expanded':last.revenue_inr<first.revenue_inr?'Revenue contracted':'Revenue remained level'):'Financial journey'}{pivots.length?' as the business evolved':''}.</h2>
    <p>{first&&last?(first===last?'The simulated verified revenue was '+crore(first.revenue_inr_cr)+' in '+first.fy_label+'.':'Simulated verified revenue moved from '+crore(first.revenue_inr_cr)+' in '+first.fy_label+' to '+crore(last.revenue_inr_cr)+' in '+last.fy_label+'. '):'No simulated verified revenue is available. '}{lastProfit?'The latest simulated verified profit was '+crore(lastProfit.profit_inr_cr)+' in '+lastProfit.fy_label+'. ':''}{failures.length?'The timeline records '+failures.length+' discontinued product'+(failures.length===1?'':'s')+'. ':''}{data.revenue_gaps.length?'Financial data is missing for '+data.revenue_gaps.join(', ')+'. ':''}{latest?.confidence_badge==='ESTIMATED'?'The latest revenue figure is estimated, not verified.':''}</p>
    <div className="story-links"><button onClick={()=>sectionLink('financials')}>Explore financials ↓</button><button onClick={()=>sectionLink('timeline')}>View milestones ↓</button></div></div>
    <div className="metrics"><div><span>Latest available revenue</span><strong>{crore(latest?.revenue_inr_cr)}</strong><small>{latest?.fy_label||'No data'} · {latest?badge[latest.confidence_badge]:'Unavailable'}</small></div><div><span>Latest simulated verified profit</span><strong className={lastProfit?.profit_inr<0?'negative':''}>{crore(lastProfit?.profit_inr_cr)}</strong><small>{lastProfit?.fy_label||'No data'}</small></div><div><span>Revenue gaps</span><strong>{data.revenue_gaps.length}</strong><small>Financial year{data.revenue_gaps.length===1?'':'s'} without figures</small></div></div>
  </section>
}

function App(){
  const [companies,setCompanies]=useState([]),[data,setData]=useState(null),[query,setQuery]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(true),[selection,setSelection]=useState(null),[filter,setFilter]=useState('ALL')
  const request=useRef(0)
  async function selectCompany(cin){
    const token=++request.current
    setBusy(true);setError('');setSelection(null);setFilter('ALL')
    try{const detail=await getCompany(cin);if(token!==request.current)return;setData(detail);const url=new URL(location.href);url.searchParams.set('cin',detail.company.cin);history.replaceState({},'',url)}
    catch(e){if(token===request.current){setData(null);setError(e.message)}}
    finally{if(token===request.current)setBusy(false)}
  }
  async function initialize(){
    setBusy(true);setError('')
    try{const list=await searchCompanies();setCompanies(list);const cin=new URL(location.href).searchParams.get('cin')||list.find(c=>c.brand_name==='Neelrekha')?.cin||list[0]?.cin;if(cin)await selectCompany(cin);else setError('No companies in the dataset.')}
    catch(e){setError(e.message)}finally{setBusy(false)}
  }
  useEffect(()=>{initialize()},[])
  const filtered=companies.filter(c=>[c.legal_name,c.brand_name,c.cin].some(v=>v.toLowerCase().includes(query.trim().toLowerCase())))
  function search(e){e.preventDefault(); const term=query.trim();if(cinPattern.test(term.toUpperCase())||term.length===21){selectCompany(term);return} if(filtered.length===1)selectCompany(filtered[0].cin);else if(!filtered.length)setError('No company matches that name or CIN.');}
  return <>
    <header><div className="header-inner"><a href="./" className="brand"><span className="logo-mark">T</span><span>trajectory<span className="brand-dot">.</span></span></a><nav aria-label="Dashboard navigation"><button onClick={()=>sectionLink('overview')}>Overview</button><button onClick={()=>sectionLink('financials')}>Financials</button><button onClick={()=>sectionLink('timeline')}>Timeline</button><button onClick={()=>sectionLink('quality')}>Data quality</button></nav><span className="mode"><i/> {sourceMode}</span></div></header>
    <main>
      <div className="workspace-head"><div><span className="eyebrow">Indian company intelligence</span><h1>Company trajectory</h1></div><div className="demo-label"><span/> Fictional dataset</div></div>
      <section className="company-picker" aria-label="Choose a company"><form onSubmit={search}><label htmlFor="company-search">Find a company by name or CIN</label><div className="search-line"><input id="company-search" value={query} onChange={e=>{setQuery(e.target.value);setError('')}} placeholder="e.g. Neelrekha or U62010TG2019PTC900001"/><button type="submit">Search</button></div></form><div className="company-options">{filtered.map(c=><button key={c.cin} className={data?.company.cin===c.cin?'selected':''} onClick={()=>selectCompany(c.cin)}>{c.brand_name}<small>{c.cin}</small></button>)}</div>{!filtered.length&&<p className="muted">No matching company found.</p>}</section>
      {error&&<div className="alert" role="alert"><strong>{error}</strong><button onClick={()=>{setQuery('');initialize()}}>Reset / retry</button></div>}
      {busy&&<p role="status" className="loading">Loading company records…</p>}
      {data&&<><div className="identity"><div><h2>{data.company.legal_name}</h2><div className="identity-meta"><code>{data.company.cin}</code><Badge type="neutral">{data.company.current_status}</Badge></div></div><span className="identity-side">Source: fictional filing snapshots</span></div>
      <Story data={data}/>
      <section id="financials" className="section"><div className="section-heading"><div><h2>Financial performance</h2><p>Recorded values, estimates and missing periods are shown separately.</p></div></div>
      <FinancialChart rows={data.financials} onEvidence={setSelection}/>
      <div className="table-shell"><table><thead><tr><th>Financial year</th><th>Revenue</th><th>Profit</th><th>Revenue YoY</th><th>Confidence</th><th>Evidence</th></tr></thead><tbody>{data.financials.map(r=><tr key={r.fiscal_year}><td><strong>{r.fy_label}</strong><small>{r.fiscal_year}</small></td><td>{crore(r.revenue_inr_cr)}</td><td className={r.profit_inr<0?'negative':''}>{crore(r.profit_inr_cr)}</td><td>{r.revenue_yoy_pct==null?'—':r.revenue_yoy_pct+'%'}</td><td><Badge type={badgeClass(r.confidence_badge)}>{badge[r.confidence_badge]}</Badge>{r.footnote_caveat&&r.confidence_badge!=='MISSING'&&<small className="footnote">Footnote available</small>}</td><td><button className="text-btn" onClick={()=>setSelection({kind:'financial',record:r})}>Inspect ↗</button></td></tr>)}</tbody></table></div>
      <p className="fine-print">YoY is calculated only for consecutive simulated verified years. Missing values are shown as —, not zero.</p></section>
      <div className="detail-grid"><section id="timeline" className="section panel timeline"><div className="section-heading"><div><h2>Company timeline</h2><p>What happened and when.</p></div><select aria-label="Filter timeline" value={filter} onChange={e=>setFilter(e.target.value)}><option value="ALL">All events</option>{[...new Set(data.timeline_events.map(e=>e.category))].map(c=><option key={c} value={c}>{eventNames[c]}</option>)}</select></div>
      {data.timeline_events.filter(e=>filter==='ALL'||filter===e.category).map(e=><article key={e.id} className={'event '+(e.category==='FAILED_PRODUCT'?'failure':'')}><div className="event-top"><time dateTime={e.event_date}>{date(e.event_date)}</time><Badge type={e.category==='FAILED_PRODUCT'?'danger':e.category==='PIVOT'?'verified':'neutral'}>{eventNames[e.category]}</Badge></div><h3>{e.title}</h3><p>{e.summary}</p><button className="text-btn" onClick={()=>setSelection({kind:'event',record:e})}>View source ↗</button></article>)}
      </section><section id="quality" className="section panel quality"><div className="section-heading"><div><h2>Data quality</h2><p>What we found and how we handled it.</p></div><span className="issue-count">{data.data_issues.length}</span></div>{data.data_issues.length?data.data_issues.map((issue,i)=><article key={i} className="issue"><span className={'issue-marker '+(issue.type==='REVENUE_GAP'?'missing-marker':'')}/><div><h3>{issueNames[issue.type]||issue.type} <small>{issue.fiscal_year}</small></h3><p>{issue.handling}</p><button className="text-btn" onClick={()=>setSelection({kind:'financial',record:data.financials.find(r=>r.fiscal_year===issue.fiscal_year)})}>Inspect record ↗</button></div></article>):<p>No known quality issues in this snapshot.</p>}</section></div>
      </>}
      <footer><span>Trajectory · Structured company intelligence</span><span>All data and citations are fictional. No real MCA verification.</span></footer>
    </main><EvidenceDrawer selection={selection} onClose={()=>setSelection(null)}/>
  </>
}

createRoot(document.getElementById('root')).render(<App/>)
