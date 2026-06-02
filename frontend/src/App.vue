<template>
  <div class="app-layout">
    <aside class="sidebar">
      <div class="logo">
        <h2>电力调度系统</h2>
      </div>
      <nav>
        <router-link to="/forecast" class="nav-item">
          <span class="nav-icon">📈</span>负荷预测
        </router-link>
        <router-link to="/errors" class="nav-item">
          <span class="nav-icon">📊</span>误差分析
        </router-link>
        <router-link to="/dispatch" class="nav-item">
          <span class="nav-icon">⚡</span>机组调度
        </router-link>
        <router-link to="/cost" class="nav-item">
          <span class="nav-icon">💰</span>成本看板
        </router-link>
      </nav>
    </aside>
    <main class="main-content">
      <router-view />
    </main>
    <Toast ref="toastRef" />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import Toast from './components/common/Toast.vue'
import { setToastRef } from './api'

const toastRef = ref(null)

onMounted(() => {
  setToastRef(toastRef.value)
})
</script>
