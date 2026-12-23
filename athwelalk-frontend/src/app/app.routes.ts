// Public and signed-in routes
import { Routes } from '@angular/router';
import { adminGuard, signedInGuard } from './core/guards';

export const routes: Routes = [
  { path: '', title: 'Athwela LK', loadComponent: () => import('./pages/home/home').then((m) => m.Home) },
  {
    path: 'chat',
    title: 'Chat with Athwela AI',
    canActivate: [signedInGuard],
    loadComponent: () => import('./pages/chat/chat').then((m) => m.Chat),
  },
  {
    path: 'chat/:id',
    title: 'Chat with Athwela AI',
    canActivate: [signedInGuard],
    loadComponent: () => import('./pages/chat/chat').then((m) => m.Chat),
  },
  { path: 'qa', title: 'Questions and answers', loadComponent: () => import('./pages/qa/qa').then((m) => m.Qa) },
  {
    path: 'checklist',
    title: 'My checklists',
    canActivate: [signedInGuard],
    loadComponent: () => import('./pages/checklists/checklists').then((m) => m.Checklists),
  },
  {
    path: 'checklist/:id',
    title: 'Checklist',
    canActivate: [signedInGuard],
    loadComponent: () => import('./pages/checklist-detail/checklist-detail').then((m) => m.ChecklistDetailPage),
  },
  { path: 'sign-in', title: 'Sign in', loadComponent: () => import('./pages/login/login').then((m) => m.Login) },
  { path: 'register', title: 'Register', loadComponent: () => import('./pages/register/register').then((m) => m.Register) },
  {
    path: 'admin',
    title: 'Admin',
    canActivate: [adminGuard],
    loadChildren: () => import('./pages/admin/admin.routes').then((m) => m.adminRoutes),
  },
  { path: '**', redirectTo: '' },
];
