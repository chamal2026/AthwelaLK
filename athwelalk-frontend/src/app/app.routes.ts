
import { Routes } from '@angular/router';
import { Layout } from './layout/layout';
import { Home } from './pages/home/home';
import { Services } from './pages/services/services';
import { About } from './pages/about/about';
import { Login } from './pages/login/login';

export const routes: Routes = [
  {
    path: '',
    component: Layout,
    children: [
      {
        path: '',
        component: Home,
      },
        {
            path: 'services',
            component: Services,
        },
      {
        path: 'about',
        component: About,
      },

      {
        path: 'login',
        component: Login,
      },
    ],
  },
];

