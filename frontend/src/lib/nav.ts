import {
  Bell, BookOpen, Bot, CalendarCheck, CalendarDays, FileText, LayoutDashboard,
  ListTodo, Upload, Users, type LucideIcon,
} from 'lucide-react'
import type { Role } from '../store/auth'

export interface NavItem {
  label: string
  to: string
  icon: LucideIcon
  soon?: boolean
}

export const NAV: Record<Role, NavItem[]> = {
  student: [
    { label: 'Dashboard', to: '/student', icon: LayoutDashboard },
    { label: 'My Performance', to: '#', icon: BookOpen, soon: true },
    { label: 'Alerts & Meetings', to: '/meetings', icon: Bell },
    { label: 'Calendar', to: '#', icon: CalendarDays, soon: true },
    { label: 'Assistant', to: '#', icon: Bot, soon: true },
  ],
  parent: [
    { label: 'Dashboard', to: '/parent', icon: LayoutDashboard },
    { label: 'Child Performance', to: '#', icon: BookOpen, soon: true },
    { label: 'Alerts & Meetings', to: '/meetings', icon: Bell },
  ],
  faculty: [
    { label: 'Dashboard', to: '/faculty', icon: LayoutDashboard },
    { label: 'My Classes', to: '/classes', icon: BookOpen },
    { label: 'Alerts', to: '/alerts', icon: Bell },
    { label: 'Meetings', to: '/meetings', icon: CalendarCheck },
    { label: 'Data Entry', to: '/data-entry', icon: Upload },,
    { label: 'Calendar', to: '#', icon: CalendarDays, soon: true },
    { label: 'Tasks', to: '#', icon: ListTodo, soon: true },
    { label: 'Assistant', to: '#', icon: Bot, soon: true },
  ],
  hod: [
    { label: 'Dashboard', to: '/hod', icon: LayoutDashboard },
    { label: 'Department Classes', to: '/classes', icon: BookOpen },
    { label: 'Alerts', to: '/alerts', icon: Bell },
    { label: 'Meetings', to: '/meetings', icon: CalendarCheck },
    { label: 'Data Entry', to: '/data-entry', icon: Upload },
    { label: 'Reports', to: '#', icon: FileText, soon: true },
    { label: 'Tasks', to: '#', icon: ListTodo, soon: true },
    { label: 'Calendar', to: '#', icon: CalendarDays, soon: true },
    { label: 'Assistant', to: '#', icon: Bot, soon: true },
  ],
  admin: [
    { label: 'Dashboard', to: '/admin', icon: LayoutDashboard },
    { label: 'All Classes', to: '/classes', icon: BookOpen },
    { label: 'Alerts', to: '/alerts', icon: Bell },
    { label: 'Meetings', to: '/meetings', icon: CalendarCheck },
    { label: 'Data Entry', to: '/data-entry', icon: Upload },
    { label: 'Reports', to: '#', icon: FileText, soon: true },
    { label: 'Users', to: '#', icon: Users, soon: true },
  ],
}