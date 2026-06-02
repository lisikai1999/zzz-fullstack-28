<template>
  <div>
    <div class="page-header">
      <h1>成本看板</h1>
      <p>发电成本分析与趋势监控</p>
    </div>

    <div class="toolbar">
      <input type="date" v-model="targetDate" />
      <button class="btn btn-primary" @click="loadCost" :disabled="loading">查看成本</button>
    </div>

    <div class="metrics-row" v-if="costData">
      <div class="metric-card">
        <div class="label">日总成本</div>
        <div class="value">{{ (costData.total_cost / 10000).toFixed(1) }}<span class="unit">万元</span></div>
      </div>
      <div class="metric-card">
        <div class="label">平均度电成本</div>
        <div class="value">{{ costData.avg_cost_per_mwh?.toFixed(1) }}<span class="unit">元/MWh</span></div>
      </div>
      <div class="metric-card">
        <div class="label">总发电量</div>
        <div class="value">{{ (costData.total_output_mwh / 1000).toFixed(1) }}<span class="unit">GWh</span></div>
      </div>
    </div>

    <div class="card" v-if="noPlan" style="text-align:center; padding:40px; color:#999;">
      <p style="font-size:16px; margin-bottom:12px;">该日期暂无调度方案</p>
      <p>请先前往 <router-link to="/dispatch" style="color:#1890ff;">机组调度</router-link> 页面生成调度方案后再查看成本</p>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-title">成本构成</div>
        <div ref="pieChartRef" class="chart-container"></div>
      </div>
      <div class="card">
        <div class="card-title">近期成本趋势</div>
        <div ref="trendChartRef" class="chart-container"></div>
      </div>
    </div>

    <div class="card" v-if="costData && costData.cost_by_unit">
      <div class="card-title">机组成本明细</div>
      <div class="table-container">
        <table>
          <thead>
            <tr>
              <th>机组</th>
              <th>类型</th>
              <th>发电成本 (万元)</th>
              <th>发电量 (MWh)</th>
              <th>平均出力 (MW)</th>
              <th>成本占比</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="unit in costData.cost_by_unit" :key="unit.unit_id">
              <td>{{ unit.unit_name }}</td>
              <td>{{ typeLabel(unit.unit_type) }}</td>
              <td>{{ (unit.total_cost / 10000).toFixed(2) }}</td>
              <td>{{ unit.total_output_mwh.toFixed(0) }}</td>
              <td>{{ unit.avg_output_mw.toFixed(0) }}</td>
              <td>
                <div class="progress-bar">
                  <div class="progress-fill" :style="{ width: unit.cost_pct + '%' }"></div>
                  <span>{{ unit.cost_pct }}%</span>
                </div>
              </td>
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
const costData = ref(null)
const trendData = ref([])
const noPlan = ref(false)

const pieOptions = computed(() => {
  if (!costData.value?.cost_by_unit) return null
  return {
    tooltip: { trigger: 'item', formatter: '{b}: {c}万元 ({d}%)' },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      data: costData.value.cost_by_unit.map(u => ({
        name: u.unit_name,
        value: Math.round(u.total_cost / 10000)
      })),
      label: { formatter: '{b}\n{d}%' },
    }]
  }
})

const trendOptions = computed(() => {
  if (!trendData.value.length) return null
  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 60, right: 20, top: 20, bottom: 30 },
    xAxis: { type: 'category', data: trendData.value.map(d => d.date) },
    yAxis: { type: 'value', name: '万元' },
    series: [{
      type: 'line',
      data: trendData.value.map(d => d.cost),
      itemStyle: { color: '#1890ff' },
      areaStyle: { color: '#1890ff20' },
      smooth: true,
    }]
  }
})

const { chartRef: pieChartRef } = useECharts(pieOptions)
const { chartRef: trendChartRef } = useECharts(trendOptions)

async function loadCost() {
  loading.value = true
  costData.value = null
  noPlan.value = false
  try {
    const plansRes = await api.get('/dispatch/plans', { params: { date: targetDate.value } })
    if (plansRes.data.length > 0) {
      const costRes = await api.get(`/dispatch/plans/${plansRes.data[0].id}/cost`)
      costData.value = costRes.data
      await loadTrend()
    } else {
      noPlan.value = true
    }
  } catch (e) { console.error(e) }
  loading.value = false
}

async function loadTrend() {
  const start = dayjs(targetDate.value).subtract(7, 'day').format('YYYY-MM-DD')
  const end = targetDate.value
  try {
    const res = await api.get('/dispatch/cost-trend', { params: { start, end } })
    trendData.value = res.data.map(d => ({ date: d.date.slice(5), cost: Math.round(d.cost / 10000) }))
  } catch (e) { /* skip */ }
}

function typeLabel(t) {
  return { coal: '煤电', gas: '燃气', hydro: '水电', nuclear: '核电' }[t] || t
}

</script>

<style scoped>
.progress-bar {
  position: relative;
  background: #f0f0f0;
  border-radius: 4px;
  height: 20px;
  min-width: 100px;
}
.progress-fill {
  height: 100%;
  background: #1890ff;
  border-radius: 4px;
  transition: width 0.3s;
}
.progress-bar span {
  position: absolute;
  right: 8px;
  top: 2px;
  font-size: 12px;
  color: #333;
}
</style>
