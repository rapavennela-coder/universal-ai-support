import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'

const NAV = [
  { to: '/', label: 'Overview', icon: '📊' },
  { to: '/applications', label: 'Applications', icon: '🧩' },
  { to: '/knowledge', label: 'Knowledge Base', icon: '📚' },
  { to: '/investigations', label: 'Investigations', icon: '🔎' },
  { to: '/feedback', label: 'Feedback', icon: '💬' },
  { to: '/settings', label: 'Settings', icon: '⚙️' },
]

export default function DashboardLayout() {
  const { email, role, logout } = useAuth()
  const navigate = useNavigate()

  return (
    <div className="flex min-h-screen">
      <aside className="w-60 shrink-0 bg-slate-900 text-slate-300 flex flex-col">
        <div className="px-5 py-5 border-b border-slate-800">
          <div className="text-white font-semibold text-lg">Universal AI Support</div>
          <div className="text-xs text-slate-500 mt-0.5">Investigation engine</div>
        </div>
        <nav className="flex-1 px-3 py-4 space-y-1">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${
                  isActive ? 'bg-brand-600 text-white' : 'hover:bg-slate-800 hover:text-white'
                }`
              }
              end={item.to === '/'}
            >
              <span>{item.icon}</span>
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="px-4 py-4 border-t border-slate-800 text-sm">
          <div className="text-white truncate">{email ?? '…'}</div>
          <div className="text-xs text-slate-500 capitalize">{role}</div>
          <button
            onClick={() => { logout(); navigate('/login') }}
            className="mt-3 w-full rounded-md bg-slate-800 px-3 py-1.5 text-slate-300 hover:bg-slate-700"
          >
            Sign out
          </button>
        </div>
      </aside>
      <main className="flex-1 overflow-x-auto p-8">
        <Outlet />
      </main>
    </div>
  )
}
