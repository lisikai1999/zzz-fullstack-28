<template>
  <div>
    <div class="page-header">
      <h1>机组调度</h1>
      <p>基于负荷预测的经济调度优化方案</p>
    </div>

    <div class="toolbar">
      <input type="date" v-model="targetDate" />
      <button class="btn btn-primary" @click="runDispatch" :disabled="loading">
        {{ loading ? '优化中...' : '生成调度方案' }}
      </button>
      <button class="btn btn-primary" @click="loadLatestPlan" :disabled="loading">加载最新方案</button>
    </div>

    <div class="metrics-row" v-if="planData">
      <div class="metric-card">
        <div class="label">方案编号</div>
        <div class="value">#{{ planData.plan_id }}</div>
      </div>
      <div class="metric-card">
        <div class="label">总发电成本</div>
        <div class="value">{{ (planData.total_cost / 10000).toFixed(1) }}<span class="unit">万元</span></div>
      </div>
      <div class="metric-card">
        <div class="label">机组数量</div>
        <div class="value">{{ planData.schedule?.length || 0 }}<span class="unit">台</span></div>
      </div>
    </div>

    <div class="card" v-if="planData">
      <div class="card-title">机组出力计划 (堆叠面积图)</div>
      <div ref="ganttChartRef" class="chart-container" style="height: 450px;"></div>
    </div>

    <div class="card" v-if="planData && planData.schedule">
      <div class="card-title">机组运行概况</div>
      <div class="table-container">
        <table>
          <thead>
            <tr>
              <th>机组名称</th>
              <th>类型</th>
              <th>最小出力 (MW)</th>
              <th>最大出力 (MW)</th>
              <th>平均出力 (MW)</th>
              <th>利用率</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="unit in unitSummary" :key="unit.unit_id">
              <td>{{ unit.unit_name }}</td>
              <td><span class="tag" :class="typeTag(unit.unit_type)">{{ typeLabel(unit.unit_type) }}</span></td>
              <td>{{ unit.min_output }}</td>
              <td>{{ unit.max_output }}</td>
              <td>{{ unit.avg_output }}</td>
              <td>{{ unit.utilization }}%</td>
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

const targetDate = ref(dayjs().subtract(7, 'day').format('YYYY-MM-DD'))
const loading = ref(false)
const planData = ref(null)
const units = ref([])

const unitSummary = computed(() => {
  if (!planData.value?.schedule) return []
  return planData.value.schedule.map(u => {
    const outputs = u.intervals.map(i => i.output_mw)
    const max_cap = units.value.find(unit => unit.id === u.unit_id)?.capacity_max_mw || Math.max(...outputs)
    return {
      unit_id: u.unit_id,
      unit_name: u.unit_name,
      unit_type: u.unit_type,
      min_output: Math.min(...outputs).toFixed(0),
      max_output: Math.max(...outputs).toFixed(0),
      avg_output: (outputs.reduce((a, b) => a + b, 0) / outputs.length).toFixed(0),
      utilization: (Math.max(...outputs) / max_cap * 100).toFixed(1),
    }
  })
})

const ganttOptions = computed(() => {
  if (!planData.value?.schedule?.length) return null
  const schedule = planData.value.schedule
  const times = schedule[0].intervals.map(i => i.timestamp.slice(11, 16))
  const colors = ['#722ed1', '#1890ff', '#2f54eb', '#13c2c2', '#52c41a', '#faad14', '#fa8c16', '#f5222d']

  const series = schedule.map((unit, idx) => ({
    name: unit.unit_name,
    type: 'line',
    stack: 'total',
    areaStyle: { opacity: 0.7 },
    lineStyle: { width: 0 },
    symbol: 'none',
    data: unit.intervals.map(i => i.output_mw),
    itemStyle: { color: colors[idx % colors.length] },
    smooth: true,
  }))

  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
    legend: { data: schedule.map(u => u.unit_name), bottom: 0, type: 'scroll' },
    grid: { left: 60, right: 20, top: 20, bottom: 50 },
    xAxis: { type: 'category', data: times, boundaryGap: false, axisLabel: { interval: 11 } },
    yAxis: { type: 'value', name: 'MW' },
    series
  }
})

const { chartRef: ganttChartRef } = useECharts(ganttOptions)

async function loadUnits() {
  try {
    const res = await api.get('/dispatch/units')
    units.value = res.data
  } catch (e) { console.error(e) }
}

async function runDispatch() {
  loading.value = true
  try {
    const res = await api.post('/dispatch/optimize', { target_date: targetDate.value, use_forecast: true, reserve_margin_pct: 5 })
    if (res.data.error) { alert(res.data.error); return }
    planData.value = { plan_id: res.data.plan_id, total_cost: res.data.total_cost, schedule: res.data.unit_schedules }
  } catch (e) { console.error(e) }
  loading.value = false
}

async function loadLatestPlan() {
  loading.value = true
  try {
    const plansRes = await api.get('/dispatch/plans', { params: { date: targetDate.value } })
    if (plansRes.data.length > 0) {
      const latest = plansRes.data[0]
      const detailRes = await api.get(`/dispatch/plans/${latest.id}`)
      planData.value = detailRes.data
    }
  } catch (e) { console.error(e) }
  loading.value = false
}

function typeLabel(t) {
  return { coal: '煤电', gas: '燃气', hydro: '水电', nuclear: '核电' }[t] || t
}

function typeTag(t) {
  return { coal: 'tag-warning', gas: 'tag-danger', hydro: 'tag-success', nuclear: 'tag-success' }[t] || ''
}

loadUnits()
</script>
