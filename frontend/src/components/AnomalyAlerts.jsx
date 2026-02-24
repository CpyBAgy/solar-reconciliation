import { Alert, Card, Space, Badge } from 'antd'
import { WarningOutlined, ExclamationCircleOutlined } from '@ant-design/icons'

const SEVERITY_CONFIG = {
  high: {
    color: 'error',
    icon: <WarningOutlined />,
    label: 'Высокая',
  },
  medium: {
    color: 'warning',
    icon: <ExclamationCircleOutlined />,
    label: 'Средняя',
  },
  low: {
    color: 'default',
    icon: <ExclamationCircleOutlined />,
    label: 'Низкая',
  },
}

function AnomalyAlerts({ anomalies }) {
  if (!anomalies || anomalies.length === 0) {
    return (
      <Card title="Аномалии">
        <Alert
          message="Аномалий не обнаружено"
          type="success"
          showIcon
        />
      </Card>
    )
  }

  return (
    <Card
      title={
        <Space>
          <span>Аномалии</span>
          <Badge count={anomalies.length} showZero style={{ backgroundColor: '#ff4d4f' }} />
        </Space>
      }
    >
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        {anomalies.map((anomaly, index) => {
          const config = SEVERITY_CONFIG[anomaly.severity] || SEVERITY_CONFIG.low

          return (
            <Alert
              key={index}
              message={
                <Space>
                  {config.icon}
                  <strong>{anomaly.type}</strong>
                  <Badge count={config.label} style={{
                    backgroundColor: config.color === 'error' ? '#ff4d4f' :
                                    config.color === 'warning' ? '#faad14' : '#d9d9d9'
                  }} />
                </Space>
              }
              description={
                <div>
                  <p>{anomaly.description}</p>
                  {anomaly.details && (
                    <div style={{ marginTop: 8, fontSize: '12px', color: '#8c8c8c' }}>
                      {Object.entries(anomaly.details).map(([key, value]) => (
                        <div key={key}>
                          <strong>{key}:</strong> {typeof value === 'object' ? JSON.stringify(value) : value}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              }
              type={config.color}
              showIcon
            />
          )
        })}
      </Space>
    </Card>
  )
}

export default AnomalyAlerts