<template>
  <Transition name="toast-fade">
    <div v-if="visible" class="toast-container" :class="'toast-' + type">
      <span class="toast-msg">{{ message }}</span>
      <button class="toast-close" @click="visible = false">&times;</button>
    </div>
  </Transition>
</template>

<script setup>
import { ref } from 'vue'

const visible = ref(false)
const message = ref('')
const type = ref('error')
let timer = null

function show(msg, msgType = 'error', duration = 4000) {
  message.value = msg
  type.value = msgType
  visible.value = true
  clearTimeout(timer)
  timer = setTimeout(() => { visible.value = false }, duration)
}

defineExpose({ show })
</script>

<style scoped>
.toast-container {
  position: fixed;
  top: 20px;
  right: 20px;
  z-index: 9999;
  padding: 12px 20px;
  border-radius: 6px;
  font-size: 14px;
  display: flex;
  align-items: center;
  gap: 12px;
  box-shadow: 0 4px 12px rgba(0,0,0,0.15);
  max-width: 400px;
}
.toast-error { background: #fff2f0; border: 1px solid #ffccc7; color: #cf1322; }
.toast-success { background: #f6ffed; border: 1px solid #b7eb8f; color: #389e0d; }
.toast-warning { background: #fffbe6; border: 1px solid #ffe58f; color: #d48806; }
.toast-close {
  background: none;
  border: none;
  font-size: 18px;
  cursor: pointer;
  color: inherit;
  opacity: 0.6;
}
.toast-close:hover { opacity: 1; }
.toast-fade-enter-active, .toast-fade-leave-active { transition: all 0.3s; }
.toast-fade-enter-from, .toast-fade-leave-to { opacity: 0; transform: translateX(20px); }
</style>
