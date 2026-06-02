import { ref, onMounted, onUnmounted, watch } from 'vue'
import * as echarts from 'echarts'

export function useECharts(optionsRef) {
  const chartRef = ref(null)
  let chart = null

  onMounted(() => {
    if (chartRef.value) {
      chart = echarts.init(chartRef.value)
      if (optionsRef.value) chart.setOption(optionsRef.value)
    }
    window.addEventListener('resize', handleResize)
  })

  onUnmounted(() => {
    window.removeEventListener('resize', handleResize)
    if (chart) chart.dispose()
  })

  watch(optionsRef, (opts) => {
    if (chart && opts) chart.setOption(opts, true)
  }, { deep: true })

  function handleResize() {
    if (chart) chart.resize()
  }

  return { chartRef }
}
