import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'
import AnimalDiseaseDashboard from '@/views/AnimalDiseaseDashboard.vue'
import TrainingEvidenceView from '@/views/TrainingEvidenceView.vue'
import CertificationEvidenceView from '@/views/CertificationEvidenceView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/dashboard', name: 'dashboard', component: AnimalDiseaseDashboard },
    { path: '/training-evidence', name: 'training-evidence', component: TrainingEvidenceView },
    { path: '/certification-evidence', name: 'certification-evidence', component: CertificationEvidenceView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
