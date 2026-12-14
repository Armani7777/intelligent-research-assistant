import type { Component } from 'vue'
import { BookOpen, Compass, FileText, FolderKanban, LayoutDashboard, Library, MessageSquareQuote, Network, NotebookPen, Settings, Table2 } from 'lucide-vue-next'

export interface NavItem { key: string; to: string; icon: Component; future?: boolean; match: string }
export const navItems: NavItem[] = [
  { key: 'overview', to: '/app/overview', icon: LayoutDashboard, match: '/app/overview' },
  { key: 'projects', to: '/app/projects', icon: FolderKanban, match: '/app/projects' },
  { key: 'discover', to: '/app/discover', icon: Compass, match: '/app/discover' },
  { key: 'library', to: '/app/library', icon: Library, match: '/app/library' },
  { key: 'notes', to: '/app/notes', icon: NotebookPen, match: '/app/notes' },
  { key: 'assistant', to: '/app/assistant', icon: MessageSquareQuote, match: '/app/assistant' },
  { key: 'documents', to: '/app/documents/d1', icon: FileText, match: '/app/documents' },
]
export const futureItems: NavItem[] = [
  { key: 'explore', to: '/app/explore', icon: Network, future: true, match: '/app/explore' },
  { key: 'reviews', to: '/app/reviews/r1', icon: Table2, future: true, match: '/app/reviews' },
]
export const settingsItem: NavItem = { key: 'settings', to: '/app/settings', icon: Settings, match: '/app/settings' }
export const readerIcon = BookOpen
