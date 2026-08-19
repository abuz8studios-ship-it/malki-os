import { NavLink } from 'react-router-dom';
import {
  MessageSquare, LayoutDashboard, DollarSign, Database,
  History, Users, Settings as SettingsIcon, Plug
} from 'lucide-react';

const ITEMS = [
  { to: '/chat',        icon: MessageSquare,    label: 'Chat' },
  { to: '/dashboard',   icon: LayoutDashboard,  label: 'Dashboard' },
  { to: '/agents',      icon: Users,            label: 'Agents' },
  { to: '/connections', icon: Plug,             label: 'Connections' },
  { to: '/memory',      icon: Database,         label: 'Memory' },
  { to: '/messages',    icon: History,          label: 'Messages' },
  { to: '/cost',        icon: DollarSign,       label: 'Cost' },
  { to: '/settings',    icon: SettingsIcon,     label: 'Settings' },
];

export function Sidebar() {
  return (
    <aside style={{ background: '#FFFCF5', borderRight: '1px solid var(--rule)' }} className="flex flex-col">
      <div className="px-5 py-5 flex items-center gap-3" style={{ borderBottom: '1px solid var(--rule)' }}>
        <div className="w-10 h-10 rounded-xl text-white font-bold flex items-center justify-center text-lg shadow-md"
             style={{ background: 'linear-gradient(135deg, var(--primary), var(--coral))' }}>M</div>
        <div>
          <div className="font-medium leading-tight" style={{ fontFamily: 'Fraunces, serif', fontSize: 18 }}>Malki OS</div>
          <div className="text-[11px]" style={{ color: 'var(--muted)' }}>Sovereign mind</div>
        </div>
      </div>
      <nav className="flex-1 p-3 flex flex-col gap-1">
        {ITEMS.map(({ to, icon: Icon, label }) => (
          <NavLink key={to} to={to}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition ` +
              (isActive ? 'font-semibold' : 'hover:bg-bg')
            }
            style={({ isActive }) => isActive ? {
              background: 'linear-gradient(90deg, rgba(255,138,91,.12), transparent)',
              color: 'var(--coral)',
            } : { color: 'var(--ink)' }}>
            <Icon size={16} />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>
      <div className="p-4 text-[12px] text-right" style={{
          color: 'var(--primary)', fontFamily: 'Fraunces, serif',
          borderTop: '1px solid var(--rule)' }} dir="rtl">
        بسم الله الرحمن الرحيم
      </div>
    </aside>
  );
}
