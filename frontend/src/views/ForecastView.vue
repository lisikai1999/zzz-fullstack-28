<template>
  <div>
    <div class="page-header">
      <h1>负荷预测</h1>
      <p>基于时序分解+温度修正的未来24小时负荷预测</p>
    </div>

    <div class="toolbar">
      <input type="date" v-model="targetDate" />
      <button class="btn btn-primary" @click="runForecast" :disabled="loading">
        {{ loading ? '预测中...' : '执行预测' }}
      </button>
      <button class="btn btn-primary" @click="loadComparison" :disabled="loading">查看对比</button>
      <button class="btn" style="background:#f0f0f0;" @click="showTempPanel = !showTempPanel">
        {{ showTempPanel ? '收起温度设置' : '温度预测输入' }}
      </button>
    </div>

    <div class="card" v-if="showTempPanel">
      <div class="card-title">
        温度预测输入
        <button class="btn" style="margin-left:12px; font-size:12px; padding:4px 10px; background:#f6ffed; color:#389e0d;" @click="fillHistoricalTemp">
          自动填充历史同期
        </button>
        <span v-if="tempRefDate" style="margin-left:8px; font-size:12px; color:#999;">参考日期: {{ tempRefDate }}</span>
      </div>
      <div class="temp-grid">
        <div v-for="h in 24" :key="h - 1" class="temp-input-item">
          <label>{{ String(h - 1).padStart(2, '0') }}:00</label>
          <input type="number" v-model.number="tempInputs[h - 1]" step="0.5" placeholder="-" />
        </div>
      </div>
      <p style="margin-top:8px; font-size:12px; color:#999;">留空则使用系统内已有温度数据；填写后将覆盖对应时段的温度预测值</p>
    </div>

    <div class="metrics-row" v-if="metrics">
      <div class="metric-card">
        <div class="label">峰值负荷</div>
        <div class="value">{{ metrics.peak }}<span class="unit">MW</span></div>
      </div>
      <div class="metric-card">
        <div class="label">谷值负荷</div>
        <div class="value">{{ metrics.valley }}<span class="unit">MW</span></div>
      </div>
      <div class="metric-card">
        <div class="label">平均负荷</div>
        <div class="value">{{ metrics.avg }}<span class="unit">MW</span></div>
      </div>
      <div class="metric-card">
        <div class="label">峰谷差率</div>
        <div class="value">{{ metrics.peakValleyRatio }}<span class="unit">%</span></div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">负荷预测曲线 (实际 vs 预测 + 置信区间)</div>
      <div ref="chartRef" class="chart-container"></div>
    </div>

    <div class="card" v-if="forecastData.length">
      <div class="card-title">预测明细</div>
      <div class="table-container">
        <table>
          <thead>
            <tr>
              <th>时间</th>
              <th>预测值 (MW)</th>
              <th>下界 (MW)</th>
              <th>上界 (MW)</th>
              <th>实际值 (MW)</th>
              <th>误差</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(item, idx) in forecastData.filter((_, i) => i % 4 === 0)" :key="idx">
              <td>{{ item.timestamp.slice(11, 16) }}</td>
              <td>{{ item.predicted_mw }}</td>
              <td>{{ item.lower_bound_mw }}</td>
              <td>{{ item.upper_bound_mw }}</td>
              <td>{{ item.actual_mw || '-' }}</td>
              <td>
                <span v-if="item.actual_mw" :class="errorClass(item)">
                  {{ ((item.actual_mw - item.predicted_mw) / item.actual_mw * 100).toFixed(1) }}%
                </span>
                <span v-else>-</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useECharts } from '../composables/useECharts'
import api from '../api'
import dayjs from 'dayjs'

const targetDate = ref(dayjs().subtract(7, 'day').format('YYYY-MM-DD'))
const forecastData = ref([])
const loading = ref(false)
const showTempPanel = ref(false)
const tempInputs = ref(Array(24).fill(null))
const tempRefDate = ref('')

const metrics = computed(() => {
  if (!forecastData.value.length) return null
  const predictions = forecastData.value.map(d => d.predicted_mw)
  const peak = Math.max(...predictions)
  const valley = Math.min(...predictions)
  const avg = (predictions.reduce((a, b) => a + b, 0) / predictions.length)
  return {
    peak: peak.toFixed(0),
    valley: valley.toFixed(0),
    avg: avg.toFixed(0),
    peakValleyRatio: ((peak - valley) / valley * 100).toFixed(1)
  }
})

const chartOptions = computed(() => {
  if (!forecastData.value.length) return null
  const times = forecastData.value.map(d => d.timestamp.slice(11, 16))
  const predicted = forecastData.value.map(d => d.predicted_mw)
  const lower = forecastData.value.map(d => d.lower_bound_mw)
  const upper = forecastData.value.map(d => d.upper_bound_mw)
  const actual = forecastData.value.map(d => d.actual_mw)

  const series = [
    { name: '置信下界', type: 'line', data: lower, lineStyle: { opacity: 0 }, stack: 'band', symbol: 'none', areaStyle: { opacity: 0 } },
    { name: '置信区间', type: 'line', data: upper.map((v, i) => v - lower[i]), lineStyle: { opacity: 0 }, stack: 'band', symbol: 'none', areaStyle: { color: '#1890ff20' } },
    { name: '预测值', type: 'line', data: predicted, itemStyle: { color: '#1890ff' }, lineStyle: { width: 2 }, symbol: 'none', smooth: true },
  ]

  if (actual.some(v => v !== null)) {
    series.push({ name: '实际值', type: 'line', data: actual, itemStyle: { color: '#f5222d' }, lineStyle: { width: 2 }, symbol: 'none', smooth: true })
  }

  return {
    tooltip: { trigger: 'axis' },
    legend: { data: series.filter(s => s.name !== '置信下界').map(s => s.name), bottom: 0 },
    grid: { left: 60, right: 20, top: 20, bottom: 40 },
    xAxis: { type: 'category', data: times, axisLabel: { interval: 11 } },
    yAxis: { type: 'value', name: 'MW', axisLabel: { formatter: '{value}' } },
    series
  }
})

const { chartRef } = useECharts(chartOptions)

async function runForecast() {
  loading.value = true
  try {
    const payload = { target_date: targetDate.value, horizon_hours: 24, confidence_level: 0.95 }
    const validTemps = tempInputs.value.filter(t => t !== null && t !== '')
    if (validTemps.length === 24) {
      payload.temperature_forecast = tempInputs.value.map(Number)
    }
    const res = await api.post('/forecast/run', payload)
    forecastData.value = res.data.forecast || []
  } catch (e) {
    console.error(e)
  }
  loading.value = false
}

async function loadComparison() {
  loading.value = true
  try {
    const res = await api.get('/forecast/comparison', { params: { date: targetDate.value } })
    forecastData.value = res.data || []
  } catch (e) {
    console.error(e)
  }
  loading.value = false
}

async function fillHistoricalTemp() {
  try {
    const res = await api.get('/forecast/historical-temperature', { params: { date: targetDate.value } })
    const data = res.data
    tempRefDate.value = data.ref_date
    data.hourly.forEach((item, idx) => {
      if (item.temperature !== null) {
        tempInputs.value[idx] = item.temperature
      }
    })
  } catch (e) { console.error(e) }
}

function errorClass(item) {
  const err = Math.abs((item.actual_mw - item.predicted_mw) / item.actual_mw * 100)
  if (err > 5) return 'tag tag-danger'
  if (err > 3) return 'tag tag-warning'
  return 'tag tag-success'
}

</script>

<style scoped>
.temp-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(100px, 1fr));
  gap: 8px;
}
.temp-input-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.temp-input-item label {
  font-size: 12px;
  color: #666;
}
.temp-input-item input {
  width: 100%;
  padding: 4px 8px;
  border: 1px solid #d9d9d9;
  border-radius: 4px;
  font-size: 13px;
}
</style>
