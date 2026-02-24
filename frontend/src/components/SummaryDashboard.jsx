import { Row, Col, Card, Statistic } from 'antd'
import {
  CheckCircleOutlined,
  CloseCircleOutlined,
  ExclamationCircleOutlined,
  PercentageOutlined,
} from '@ant-design/icons'

function SummaryDashboard({ metrics }) {
  if (!metrics) return null

  const matchRate = metrics.match_rate || 0

  return (
    <Row gutter={[16, 16]}>
      <Col xs={24} sm={12} lg={6}>
        <Card>
          <Statistic
            title="Всего транзакций (A)"
            value={metrics.total_source}
            prefix={<CheckCircleOutlined />}
            valueStyle={{ color: '#1890ff' }}
          />
        </Card>
      </Col>
      <Col xs={24} sm={12} lg={6}>
        <Card>
          <Statistic
            title="Всего транзакций (B)"
            value={metrics.total_target}
            prefix={<CheckCircleOutlined />}
            valueStyle={{ color: '#1890ff' }}
          />
        </Card>
      </Col>
      <Col xs={24} sm={12} lg={6}>
        <Card>
          <Statistic
            title="Сопоставлено"
            value={metrics.matched}
            prefix={<CheckCircleOutlined />}
            valueStyle={{ color: '#52c41a' }}
          />
        </Card>
      </Col>
      <Col xs={24} sm={12} lg={6}>
        <Card>
          <Statistic
            title="Расхождения"
            value={metrics.mismatched}
            prefix={<CloseCircleOutlined />}
            valueStyle={{ color: '#ff4d4f' }}
          />
        </Card>
      </Col>
      <Col xs={24} sm={12} lg={6}>
        <Card>
          <Statistic
            title="Отсутствуют в B"
            value={metrics.missing_in_target}
            prefix={<ExclamationCircleOutlined />}
            valueStyle={{ color: '#faad14' }}
          />
        </Card>
      </Col>
      <Col xs={24} sm={12} lg={6}>
        <Card>
          <Statistic
            title="Отсутствуют в A"
            value={metrics.missing_in_source}
            prefix={<ExclamationCircleOutlined />}
            valueStyle={{ color: '#faad14' }}
          />
        </Card>
      </Col>
      <Col xs={24} sm={12} lg={6}>
        <Card>
          <Statistic
            title="Дубликаты"
            value={metrics.duplicates}
            prefix={<ExclamationCircleOutlined />}
            valueStyle={{ color: '#722ed1' }}
          />
        </Card>
      </Col>
      <Col xs={24} sm={12} lg={6}>
        <Card>
          <Statistic
            title="Процент совпадения"
            value={matchRate.toFixed(2)}
            suffix="%"
            prefix={<PercentageOutlined />}
            valueStyle={{ color: matchRate >= 95 ? '#52c41a' : matchRate >= 80 ? '#faad14' : '#ff4d4f' }}
          />
        </Card>
      </Col>
    </Row>
  )
}

export default SummaryDashboard