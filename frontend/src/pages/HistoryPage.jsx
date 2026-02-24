import { useEffect, useState } from 'react'
import { Layout, Typography, Button, Table, Tag, Space, Spin, Alert, Progress, Statistic } from 'antd'
import { useNavigate } from 'react-router-dom'
import { ArrowLeftOutlined, EyeOutlined, ReloadOutlined } from '@ant-design/icons'
import { reconciliationAPI } from '../api/client'

const { Header, Content } = Layout
const { Title } = Typography

function HistoryPage() {
  const navigate = useNavigate()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [data, setData] = useState([])

  const fetchHistory = async () => {
    try {
      setLoading(true)
      setError(null)
      const history = await reconciliationAPI.getHistory(100)
      setData(history)
    } catch (err) {
      setError(err.message || 'Ошибка при загрузке истории')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchHistory()
  }, [])

  const columns = [
    {
      title: 'Job ID',
      dataIndex: 'job_id',
      key: 'job_id',
      width: 280,
      render: (jobId) => <code>{jobId}</code>,
    },
    {
      title: 'Дата создания',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 180,
      render: (date) => new Date(date).toLocaleString('ru-RU'),
      sorter: (a, b) => new Date(b.created_at) - new Date(a.created_at),
      defaultSortOrder: 'ascend',
    },
    {
      title: 'Транзакций',
      key: 'transactions',
      width: 120,
      render: (_, record) => (
        <Space direction="vertical" size="small">
          <span>A: {record.metrics?.total_source || 0}</span>
          <span>B: {record.metrics?.total_target || 0}</span>
        </Space>
      ),
    },
    {
      title: 'Match Rate',
      dataIndex: ['metrics', 'match_rate'],
      key: 'match_rate',
      width: 150,
      render: (matchRate) => {
        const rate = matchRate || 0
        const color = rate >= 90 ? 'success' : rate >= 70 ? 'warning' : 'exception'
        return (
          <Space direction="vertical" size="small" style={{ width: '100%' }}>
            <Progress percent={rate} size="small" status={color} />
          </Space>
        )
      },
      sorter: (a, b) => (a.metrics?.match_rate || 0) - (b.metrics?.match_rate || 0),
    },
    {
      title: 'Результаты',
      key: 'results',
      width: 200,
      render: (_, record) => (
        <Space size="small" wrap>
          {record.metrics?.matched > 0 && (
            <Tag color="success">{record.metrics.matched} OK</Tag>
          )}
          {record.metrics?.mismatched > 0 && (
            <Tag color="error">{record.metrics.mismatched} ошибок</Tag>
          )}
          {record.metrics?.missing_in_target > 0 && (
            <Tag color="warning">{record.metrics.missing_in_target} отс. в B</Tag>
          )}
          {record.metrics?.missing_in_source > 0 && (
            <Tag color="warning">{record.metrics.missing_in_source} отс. в A</Tag>
          )}
        </Space>
      ),
    },
    {
      title: 'Аномалии',
      dataIndex: 'anomalies_count',
      key: 'anomalies_count',
      width: 100,
      render: (count) => {
        if (count === 0) return <Tag color="success">Нет</Tag>
        return <Tag color="error">{count}</Tag>
      },
      sorter: (a, b) => (a.anomalies_count || 0) - (b.anomalies_count || 0),
    },
    {
      title: 'Действия',
      key: 'actions',
      width: 120,
      fixed: 'right',
      render: (_, record) => (
        <Button
          type="primary"
          size="small"
          icon={<EyeOutlined />}
          onClick={() => navigate(`/result/${record.job_id}`)}
        >
          Открыть
        </Button>
      ),
    },
  ]

  if (loading) {
    return (
      <Layout style={{ minHeight: '100vh' }}>
        <Content style={{ padding: '24px', display: 'flex', justifyContent: 'center', alignItems: 'center' }}>
          <Spin size="large" tip="Загрузка истории..." />
        </Content>
      </Layout>
    )
  }

  if (error) {
    return (
      <Layout style={{ minHeight: '100vh' }}>
        <Header style={{ background: '#fff', padding: '0 24px', display: 'flex', alignItems: 'center' }}>
          <Button
            icon={<ArrowLeftOutlined />}
            onClick={() => navigate('/')}
          >
            Назад
          </Button>
        </Header>
        <Content style={{ padding: '24px' }}>
          <Alert
            message="Ошибка"
            description={error}
            type="error"
            showIcon
            action={
              <Space>
                <Button onClick={fetchHistory} icon={<ReloadOutlined />}>
                  Повторить
                </Button>
                <Button onClick={() => navigate('/')}>
                  На главную
                </Button>
              </Space>
            }
          />
        </Content>
      </Layout>
    )
  }

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Header style={{ background: '#fff', padding: '0 24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Space>
          <Button
            icon={<ArrowLeftOutlined />}
            onClick={() => navigate('/')}
          >
            Назад
          </Button>
          <Title level={4} style={{ margin: 0 }}>История сверок</Title>
        </Space>
        <Button
          icon={<ReloadOutlined />}
          onClick={fetchHistory}
        >
          Обновить
        </Button>
      </Header>
      <Content style={{ padding: '24px' }}>
        {data.length === 0 ? (
          <Alert
            message="История пуста"
            description="Пока не выполнено ни одной сверки"
            type="info"
            showIcon
            action={
              <Button type="primary" onClick={() => navigate('/')}>
                Создать сверку
              </Button>
            }
          />
        ) : (
          <Table
            columns={columns}
            dataSource={data}
            rowKey="job_id"
            pagination={{
              pageSize: 20,
              showSizeChanger: true,
              showTotal: (total) => `Всего: ${total} сверок`,
            }}
            scroll={{ x: 1200 }}
          />
        )}
      </Content>
    </Layout>
  )
}

export default HistoryPage