import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  { path: '/', redirect: '/forecast' },
  { path: '/forecast', component: () => import('../views/ForecastView.vue') },
  { path: '/errors', component: () => import('../views/ErrorView.vue') },
  { path: '/dispatch', component: () => import('../views/DispatchView.vue') },
  { path: '/cost', component: () => import('../views/CostView.vue') },
]

export default createRouter({
  history: createWebHistory(),
  routes
})
