import { createRouter, createWebHistory, type RouterHistory } from 'vue-router'

import AnalyticsView from './views/AnalyticsView.vue'
import ApplicationDetailView from './views/ApplicationDetailView.vue'
import ApplicationFormView from './views/ApplicationFormView.vue'
import ApplicationsView from './views/ApplicationsView.vue'
import ContactDetailView from './views/ContactDetailView.vue'
import ContactFormView from './views/ContactFormView.vue'
import ContactsView from './views/ContactsView.vue'
import NotFoundView from './views/NotFoundView.vue'
import OrganizationFormView from './views/OrganizationFormView.vue'
import OrganizationsView from './views/OrganizationsView.vue'

export function createAppRouter(history: RouterHistory = createWebHistory()) {
  return createRouter({
    history,
    routes: [
      { path: '/', redirect: '/applications' },
      { path: '/applications', name: 'applications', component: ApplicationsView },
      // `/applications/new` must stay ahead of any `/applications/:id` route.
      { path: '/applications/new', name: 'application-new', component: ApplicationFormView },
      {
        path: '/applications/:id(\\d+)/edit',
        name: 'application-edit',
        component: ApplicationFormView,
        props: true,
      },
      {
        path: '/applications/:id(\\d+)',
        name: 'application-detail',
        component: ApplicationDetailView,
      },
      { path: '/organizations', name: 'organizations', component: OrganizationsView },
      { path: '/organizations/new', name: 'organization-new', component: OrganizationFormView },
      {
        path: '/organizations/:id(\\d+)',
        name: 'organization-edit',
        component: OrganizationFormView,
        props: true,
      },
      { path: '/analytics', name: 'analytics', component: AnalyticsView },
      { path: '/contacts', name: 'contacts', component: ContactsView },
      // `/contacts/new` must stay ahead of any `/contacts/:id` route.
      { path: '/contacts/new', name: 'contact-new', component: ContactFormView },
      {
        path: '/contacts/:id(\\d+)/edit',
        name: 'contact-edit',
        component: ContactFormView,
        props: true,
      },
      { path: '/contacts/:id(\\d+)', name: 'contact-detail', component: ContactDetailView },
      { path: '/:pathMatch(.*)*', name: 'not-found', component: NotFoundView },
    ],
  })
}
