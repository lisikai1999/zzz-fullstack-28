import axios from 'axios'

const api = axios.create({ baseURL: '/api', timeout: 30000 })

let toastRef = null

export function setToastRef(ref) {
  toastRef = ref
}

api.interceptors.response.use(
  (response) => {
    if (response.data && response.data.error) {
      toastRef?.show(response.data.error, 'error')
    }
    return response
  },
  (error) => {
    let msg = '请求失败'
    if (error.response) {
      const status = error.response.status
      if (status === 404) msg = '接口未找到'
      else if (status === 422) msg = '参数错误: ' + (error.response.data?.detail?.[0]?.msg || '请检查输入')
      else if (status >= 500) msg = '服务器内部错误'
      else msg = `请求错误 (${status})`
    } else if (error.code === 'ECONNABORTED') {
      msg = '请求超时，请稍后重试'
    } else if (!error.response) {
      msg = '网络连接失败，请检查后端服务是否启动'
    }
    toastRef?.show(msg, 'error')
    return Promise.reject(error)
  }
)

export default api
