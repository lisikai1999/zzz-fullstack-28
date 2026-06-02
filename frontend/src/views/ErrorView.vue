<template>
  <div>
    <div class="page-header">
      <h1>误差分析</h1>
      <p>预测误差监控与高误差时段原因分析</p>
    </div>

    <div class="toolbar">
      <input type="date" v-model="startDate" />
      <span>至</span>
      <input type="date" v-model="endDate" />
      <button class="btn btn-primary" @click="loadData" :disabled="loading">分析</button>
    </div>

    <div class="metrics-row" v-if="metrics">
      <div class="metric-card">
        <div class="label">MAPE</div>
        <div class="value">{{ metrics.mape }}<span class="unit">%</span></div>
      </div>
      <div class="metric-card">
        <div class="label">MAE</div>
        <div class="value">{{ metrics.mae }}<span class="unit">MW</span></div>
      </div>
      <div class="metric-card">
        <div class="label">RMSE</div>
        <div class="value">{{ metrics.rmse }}<span class="unit">MW</span></div>
      </div>
      <div class="metric-card">
        <div class="label">数据点数</div>
        <div class="value">{{ metrics.n_points }}</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-title">各时段平均MAPE</div>
        <div ref="hourlyChartRef" class="chart-container"></div>
      </div>
      <div class="card">
        <div class="card-title">误差分布</div>
        <div ref="distChartRef" class="chart-container"></div>
      </div>
    </div>

    <div class="card" v-if="flagged.length">
      <div class="card-title">高误差时段 (MAPE > 5%)</div>
      <div class="table-container">
        <table>
          <thead>
            <tr>
              <th>时间</th>
              <th>MAPE</th>
              <th>实际 (MW)</th>
              <th>预测 (MW)</th>
              <th>可能原因</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(item, idx) in flagged.slice(0, 30)" :key="idx">
              <td>{{ item.timestamp }}</td>
              <td><span class="tag tag-danger">{{ item.mape }}%</span></td>
              <td>{{ item.actual_mw }}</td>
              <td>{{ item.predicted_mw }}</td>
              <td>{{ item.likely_cause }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useECharts } from '../composables/useECharts'
import api from '../api'
import dayjs from 'dayjs'

const startDate = ref(dayjs().subtract(10, 'day').format('YYYY-MM-DD'))
const endDate = ref(dayjs().subtract(3, 'day').format('YYYY-MM-DD'))
const loading = ref(false)
const metrics = ref(null)
const hourlyData = ref([])
const distData = ref({ bins: [], counts: [] })
const flagged = ref([])

const hourlyOptions = computed(() => {
  if (!hourlyData.value.length) return null
  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 50, right: 20, top: 20, bottom: 30 },
    xAxis: { type: 'category', data: hourlyData.value.map(d => d.hour + ':00'), name: '时段' },
    yAxis: { type: 'value', name: 'MAPE(%)' },
    series: [{
      type: 'bar',
      data: hourlyData.value.map(d => d.mape),
      itemStyle: {
        color: (params) => params.value > 5 ? '#f5222d' : params.value > 3 ? '#faad14' : '#52c41a'
      }
    }]
  }
})

const distOptions = computed(() => {
  if (!distData.value.bins.length) return null
  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 50, right: 20, top: 20, bottom: 30 },
    xAxis: { type: 'category', data: distData.value.bins.map(b => `${b[0]}~${b[1]}%`), axisLabel: { rotate: 45, fontSize: 10 } },
    yAxis: { type: 'value', name: '频次' },
    series: [{ type: 'bar', data: distData.value.counts, itemStyle: { color: '#1890ff' } }]
  }
})

const { chartRef: hourlyChartRef } = useECharts(hourlyOptions)
const { chartRef: distChartRef } = useECharts(distOptions)

async function loadData() {
  loading.value = true
  try {
    const [metricsRes, hourlyRes, distRes, flaggedRes] = await Promise.all([
      api.get('/errors/metrics', { params: { start: startDate.value, end: endDate.value } }),
      api.get('/errors/by-hour', { params: { start: startDate.value, end: endDate.value } }),
      api.get('/errors/distribution', { params: { start: startDate.value, end: endDate.value } }),
      api.get('/errors/flagged', { params: { start: startDate.value, end: endDate.value } }),
    ])
    metrics.value = metricsRes.data
    hourlyData.value = hourlyRes.data
    distData.value = distRes.data
    flagged.value = flaggedRes.data
  } catch (e) {
    console.error(e)
  }
  loading.value = false
}

loadData()
</script>
