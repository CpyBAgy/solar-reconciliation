import { Card } from 'antd'
import { PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'

const COLORS = {
  matched: '#52c41a',
  mismatched: '#ff4d4f',
  missing_in_target: '#faad14',
  missing_in_source: '#fa8c16',
  duplicates: '#722ed1',
}

const STATUS_LABELS = {
  matched: 'Сопоставлено',
  mismatched: 'Расхождения',
  missing_in_target: 'Отсутствуют в B',
  missing_in_source: 'Отсутствуют в A',
  duplicates: 'Дубликаты',
}

export function StatusChart({ metrics }) {
  if (!metrics) return null

  const data = [
    { name: STATUS_LABELS.matched, value: metrics.matched, color: COLORS.matched },
    { name: STATUS_LABELS.mismatched, value: metrics.mismatched, color: COLORS.mismatched },
    { name: STATUS_LABELS.missing_in_target, value: metrics.missing_in_target, color: COLORS.missing_in_target },
    { name: STATUS_LABELS.missing_in_source, value: metrics.missing_in_source, color: COLORS.missing_in_source },
    { name: STATUS_LABELS.duplicates, value: metrics.duplicates, color: COLORS.duplicates },
  ].filter(item => item.value > 0)

  return (
    <Card title="Распределение по статусам">
      <ResponsiveContainer width="100%" height={300}>
        <PieChart>
          <Pie
            data={data}
            cx="50%"
            cy="50%"
            labelLine={false}
            label={({ name, percent }) => `${name}: ${(percent * 100).toFixed(1)}%`}
            outerRadius={80}
            fill="#8884d8"
            dataKey="value"
          >
            {data.map((entry, index) => (
              <Cell key={`cell-${index}`} fill={entry.color} />
            ))}
          </Pie>
          <Tooltip />
        </PieChart>
      </ResponsiveContainer>
    </Card>
  )
}

export function MismatchByTypeChart({ mismatches_by_type }) {
  if (!mismatches_by_type || Object.keys(mismatches_by_type).length === 0) return null

  const data = Object.entries(mismatches_by_type).map(([key, value]) => ({
    name: key,
    count: value,
  }))

  return (
    <Card title="Расхождения по типам">
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={data}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="name" />
          <YAxis />
          <Tooltip />
          <Legend />
          <Bar dataKey="count" fill="#ff4d4f" name="Количество" />
        </BarChart>
      </ResponsiveContainer>
    </Card>
  )
}

export function MismatchByMerchantChart({ mismatches_by_merchant }) {
  if (!mismatches_by_merchant || Object.keys(mismatches_by_merchant).length === 0) return null

  const data = Object.entries(mismatches_by_merchant)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 10)
    .map(([key, value]) => ({
      name: key,
      count: value,
    }))

  return (
    <Card title="Топ-10 мерчантов с расхождениями">
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={data} layout="vertical">
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis type="number" />
          <YAxis dataKey="name" type="category" width={150} />
          <Tooltip />
          <Legend />
          <Bar dataKey="count" fill="#faad14" name="Расхождений" />
        </BarChart>
      </ResponsiveContainer>
    </Card>
  )
}