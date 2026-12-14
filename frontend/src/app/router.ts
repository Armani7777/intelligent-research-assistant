import { useAuthStore } from '@/lib/auth'
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

/** `future: true` routes are V1 mockups: hidden from nav unless the prototype flag is on. */
export const appRoutes: RouteRecordRaw[] = [
  { path: 'overview', name: 'overview', component: () => import('@/features/overview/OverviewPage.vue') },
  { path: 'projects', name: 'projects', component: () => import('@/features/projects/ProjectsPage.vue') },
  { path: 'projects/:id', name: 'project', component: () => import('@/features/projects/ProjectDetailPage.vue') },
  { path: 'discover', name: 'discover', component: () => import('@/features/discover/DiscoverPage.vue') },
  { path: 'papers/:id', name: 'paper', component: () => import('@/features/papers/PaperDetailPage.vue') },
  { path: 'library', name: 'library', component: () => import('@/features/library/LibraryPage.vue') },
  { path: 'read/:assetId', name: 'read', component: () => import('@/features/reader/ReaderPage.vue') },
  { path: 'documents', name: 'documents', component: () => import('@/features/documents/DocumentsPage.vue') },
  { path: 'documents/:id', name: 'document', component: () => import('@/features/documents/DocumentPage.vue') },
  { path: 'assistant', name: 'assistant', component: () => import('@/features/assistant/AssistantPage.vue') },
  { path: 'notes', name: 'notes', component: () => import('@/features/notes/NotesPage.vue') },
  { path: 'settings', name: 'settings', component: () => import('@/features/settings/SettingsPage.vue') },
  { path: 'explore', name: 'explore', component: () => import('@/features/explore/ExplorePage.vue') },
  { path: 'reviews', name: 'reviews', component: () => import('@/features/reviews/ReviewsPage.vue') },
  { path: 'reviews/:id', name: 'review', component: () => import('@/features/reviews/ReviewPage.vue') },
]

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/app/overview' },
    { path: '/login', name: 'login', meta: { public: true }, component: () => import('@/features/auth/LoginPage.vue') },
    { path: '/register', name: 'register', meta: { public: true }, component: () => import('@/features/auth/RegisterPage.vue') },
    { path: '/app', component: () => import('@/components/layout/AppShell.vue'), children: [{ path: '', redirect: '/app/overview' }, ...appRoutes] },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/features/NotFoundPage.vue') },
  ],
  // Preserve scroll on back navigation (spec §3).
  scrollBehavior(_to, _from, saved) {
    return saved ?? { top: 0 }
  },
})

// Auth guard: everything under /app needs a session; signed-in users skip the auth pages.
router.beforeEach(async (to) => {
  const auth = useAuthStore()
  const user = await auth.load()
  if (to.meta.public) return user ? '/app/overview' : true
  if (to.path.startsWith('/app') && !user) return { path: '/login', query: { next: to.fullPath } }
  return true
})
