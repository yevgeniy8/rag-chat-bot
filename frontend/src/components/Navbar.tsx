import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../lib/auth'

interface NavbarProps {
  theme: string
  onToggleTheme: () => void
}

export default function Navbar({ theme, onToggleTheme }: NavbarProps) {
  const { token, user, setToken } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()

  const links = [
    { to: '/', label: 'Home' },
    { to: '/files', label: 'Files' },
    { to: '/analysis', label: 'Analysis' },
    { to: '/chat', label: 'Chat' }
  ]

  const handleLogout = () => {
    setToken(null)
    navigate('/login')
  }

  return (
    <header className="bg-white/80 dark:bg-slate-900/80 backdrop-blur border-b border-gray-200 dark:border-slate-800 sticky top-0 z-20">
      <nav className="max-w-6xl mx-auto flex items-center justify-between px-4 py-3">
        <div className="flex items-center gap-3">
          <span className="text-lg font-semibold text-blue-600">LLM Chat Study</span>
          <div className="flex items-center gap-2 text-sm text-gray-600 dark:text-gray-300">
            {links.map((link) => (
              <Link
                key={link.to}
                className={`px-3 py-1 rounded-full hover:bg-gray-100 dark:hover:bg-slate-800 ${location.pathname === link.to ? 'bg-gray-100 dark:bg-slate-800' : ''}`}
                to={link.to}
              >
                {link.label}
              </Link>
            ))}
          </div>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={onToggleTheme}
            className="btn-secondary text-sm"
            aria-label="Toggle theme"
          >
            {theme === 'dark' ? 'Light mode' : 'Dark mode'}
          </button>
          {token ? (
            <div className="flex items-center gap-2">
              <div className="h-8 w-8 rounded-full bg-blue-100 text-blue-700 flex items-center justify-center text-sm font-semibold">
                {user?.name?.[0]?.toUpperCase() || 'U'}
              </div>
              <div className="text-sm">
                <div className="font-semibold">{user?.name || 'User'}</div>
                <div className="text-gray-500">{user?.email}</div>
              </div>
              <button className="btn-secondary text-sm" onClick={handleLogout}>
                Logout
              </button>
            </div>
          ) : (
            <Link to="/login" className="btn-primary text-sm">
              Sign in
            </Link>
          )}
        </div>
      </nav>
    </header>
  )
}
