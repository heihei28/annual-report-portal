import {
  Bell, BookOpen, Bot, CalendarCheck, CalendarDays, Target, TrendingUp, FileText, LayoutDashboard,
  ListTodo, Layers, Upload, Milestone, Users, type LucideIcon,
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
    { label: 'Skills & Readiness', to: '/skills', icon: Target },
    { label: 'Learning Roadmap', to: '/roadmap', icon: Milestone },
    { label: 'Alerts & Meetings', to: '/meetings', icon: Bell },
    { label: 'Calendar', to: '/calendar', icon: CalendarDays },
    { label: 'Assistant', to: '/assistant', icon: Bot },
  ],
  parent: [
    { label: 'Dashboard', to: '/parent', icon: LayoutDashboard },
    { label: 'Skills & Readiness', to: '/skills', icon: Target },
    { label: 'Learning Roadmap', to: '/roadmap', icon: Milestone },
    { label: 'Alerts & Meetings', to: '/meetings', icon: Bell },
    { label: 'Calendar', to: '/calendar', icon: CalendarDays },
    { label: 'Assistant', to: '/assistant', icon: Bot },
  ],
  faculty: [
    { label: 'Dashboard', to: '/faculty', icon: LayoutDashboard },
    { label: 'My Classes', to: '/classes', icon: BookOpen },
    { label: 'Alerts', to: '/alerts', icon: Bell },
    { label: 'Meetings', to: '/meetings', icon: CalendarCheck },
    { label: 'Data Entry', to: '/data-entry', icon: Upload },
    { label: 'Calendar', to: '/calendar', icon: CalendarDays },
    { label: 'Tasks', to: '/kanban', icon: ListTodo },
    { label: 'Assistant', to: '/assistant', icon: Bot },
    { label: 'Programme impact', to: '/evaluation', icon: TrendingUp },
    { label: 'Cohort insights', to: '/cohort', icon: Layers },
    { label: 'Team builder', to: '/teams', icon: Users },
  ],
  hod: [
    { label: 'Dashboard', to: '/hod', icon: LayoutDashboard },
    { label: 'Department Classes', to: '/classes', icon: BookOpen },
    { label: 'Alerts', to: '/alerts', icon: Bell },
    { label: 'Meetings', to: '/meetings', icon: CalendarCheck },
    { label: 'Data Entry', to: '/data-entry', icon: Upload },
    { label: 'Reports', to: '/reports', icon: FileText },
    { label: 'Calendar', to: '/calendar', icon: CalendarDays },
    { label: 'Tasks', to: '/kanban', icon: ListTodo },
    { label: 'Assistant', to: '/assistant', icon: Bot },
    { label: 'Programme impact', to: '/evaluation', icon: TrendingUp },
    { label: 'Cohort insights', to: '/cohort', icon: Layers },
    { label: 'Team builder', to: '/teams', icon: Users },
  ],
  admin: [
    { label: 'Dashboard', to: '/admin', icon: LayoutDashboard },
    { label: 'All Classes', to: '/classes', icon: BookOpen },
    { label: 'Alerts', to: '/alerts', icon: Bell },
    { label: 'Meetings', to: '/meetings', icon: CalendarCheck },
    { label: 'Reports', to: '/reports', icon: FileText },
    { label: 'Calendar', to: '/calendar', icon: CalendarDays },
    { label: 'Tasks', to: '/kanban', icon: ListTodo },
    { label: 'Assistant', to: '/assistant', icon: Bot },
    { label: 'Users', to: '#', icon: Users, soon: true },
    { label: 'Programme impact', to: '/evaluation', icon: TrendingUp },
    { label: 'Cohort insights', to: '/cohort', icon: Layers },
    { label: 'Team builder', to: '/teams', icon: Users },
  ],
}