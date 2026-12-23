// Admin routes
import { Routes } from '@angular/router';
import { AdminShell } from './admin-shell';

export const adminRoutes: Routes = [
  {
    path: '',
    component: AdminShell,
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'dashboard' },
      { path: 'dashboard', title: 'Admin - Dashboard', loadComponent: () => import('./dashboard').then((m) => m.AdminDashboard) },
      { path: 'users', title: 'Admin - Users', loadComponent: () => import('./users').then((m) => m.AdminUsers) },
      { path: 'access', title: 'Admin - Plans and features', loadComponent: () => import('./access').then((m) => m.AdminAccess) },
      { path: 'knowledge', title: 'Admin - Knowledge', loadComponent: () => import('./knowledge').then((m) => m.AdminKnowledge) },
      { path: 'documents', title: 'Admin - Documents', loadComponent: () => import('./documents').then((m) => m.AdminDocuments) },
      { path: 'inbox', title: 'Admin - Q&A and messages', loadComponent: () => import('./inbox').then((m) => m.AdminInbox) },
    ],
  },
];
