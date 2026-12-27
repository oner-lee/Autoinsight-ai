import { useEffect, useState } from 'react'
import { NavLink, Route, Routes, useLocation } from 'react-router-dom'
import Home from './pages/Home'
import Discover from './pages/Discover'
import Opportunities from './pages/Opportunities'
import Bookmarks from './pages/Bookmarks'
import Profile from './pages/Profile'
import ArticleDetail from './pages/ArticleDetail'
import ImportNews from './pages/ImportNews'
import Sources from './pages/Sources'
import Customers from './pages/Customers'
import CustomerDetail from './pages/CustomerDetail'
import Briefings from './pages/Briefings'
import Research from './pages/Research'
import OpportunityEdit from './pages/OpportunityEdit'
import { STATIC_MODE } from './api'

const NAV = [
  { to: '/', label: '首页', icon: 'M3 12l9-9 9 9M5 10v10a1 1 0 001 1h3a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1h3a1 1 0 001-1V10' },
  { to: '/discover', label: '发现', icon: 'M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z' },
  { to: '/opportunities', label: '机会', icon: 'M13 7h8m0 0v8m0-8l-8 8-4-4-6 6' },
  // 静态展示版收藏只读且无意义，换成简报入口
  STATIC_MODE
    ? { to: '/briefings', label: '简报', icon: 'M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z' }
    : { to: '/bookmarks', label: '收藏', icon: 'M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z' },
  { to: '/profile', label: '我的', icon: 'M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z' }
]

export function useOnline() {
  const [online, setOnline] = useState(navigator.onLine)
  useEffect(() => {
    const on = () => setOnline(true)
    const off = () => setOnline(false)
    window.addEventListener('online', on)
    window.addEventListener('offline', off)
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', off) }
  }, [])
  return online
}

export default function App() {
  const online = useOnline()
  const loc = useLocation()
  useEffect(() => { window.scrollTo(0, 0) }, [loc.pathname])
  return (
    <div className="mx-auto min-h-screen w-full max-w-2xl">
      {!online && (
        <div className="sticky top-0 z-40 bg-warn px-3 py-1.5 text-center text-xs font-medium text-white">
          离线模式：显示已缓存内容，新闻未更新。采集需网络连接。
        </div>
      )}
      <main className="pb-20">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/discover" element={<Discover />} />
          <Route path="/opportunities" element={<Opportunities />} />
          <Route path="/opportunities/new" element={<OpportunityEdit />} />
          <Route path="/opportunities/:id/edit" element={<OpportunityEdit />} />
          <Route path="/bookmarks" element={<Bookmarks />} />
          <Route path="/profile" element={<Profile />} />
          <Route path="/article/:id" element={<ArticleDetail />} />
          <Route path="/import" element={<ImportNews />} />
          <Route path="/sources" element={<Sources />} />
          <Route path="/customers" element={<Customers />} />
          <Route path="/customers/:id" element={<CustomerDetail />} />
          <Route path="/briefings" element={<Briefings />} />
          <Route path="/research" element={<Research />} />
        </Routes>
      </main>
      <nav className="safe-bottom fixed bottom-0 left-0 right-0 z-40 border-t border-slate-200 bg-white/95 backdrop-blur dark:border-navy-700 dark:bg-navy-800/95">
        <div className="mx-auto flex max-w-2xl">
          {NAV.map(n => (
            <NavLink key={n.to} to={n.to} end={n.to === '/'}
              className={({ isActive }) =>
                `flex flex-1 flex-col items-center gap-0.5 py-2 text-[11px] ${isActive ? 'text-navy-600 dark:text-navy-200 font-semibold' : 'text-slate-400 dark:text-slate-500'}`}>
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d={n.icon} />
              </svg>
              {n.label}
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  )
}