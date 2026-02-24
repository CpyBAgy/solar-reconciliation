import { useEffect, useState } from 'react'
import { Layout, Typography, Button, Space, Spin, Alert, Row, Col, Divider } from 'antd'
import { useParams, useNavigate } from 'react-router-dom'
import { ArrowLeftOutlined, DownloadOutlined } from '@ant-design/icons'
import SummaryDashboard from '../components/SummaryDashboard'
import { StatusChart, MismatchByTypeChart, MismatchByMerchantChart } from '../components/Charts'
import MismatchTable from '../components/MismatchTable'
import AnomalyAlerts from '../components/AnomalyAlerts'
import { reconciliationAPI } from '../api/client'

const { Header, Content } = Layout
const { Title, Text } = Typography

function ResultPage() {
  const { jobId } = useParams()
  const navigate = useNavigate()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [jobData, setJobData] = useState(null)

  useEffect(() => {
    const fetchJobData = async () => {
      try {
        setLoading(true)
        const data = await reconciliationAPI.getJobResult(jobId)
        setJobData(data)
      } catch (err) {
        setError(err.message || 'Ошибка при загрузке результатов')
      } finally {
        setLoading(false)
      }
    }

    if (jobId) {
      fetchJobData()
    }
  }, [jobId])

  const handleDownload = () => {
    const url = reconciliationAPI.downloadReport(jobId)
    window.open(url, '_blank')
  }

  if (loading) {
    return (
      <Layout style={{ minHeight: '100vh' }}>
        <Content style={{ padding: '24px', display: 'flex', justifyContent: 'center', alignItems: 'center' }}>
          <Spin size="large" tip="Загрузка результатов..." />
        </Content>
      </Layout>
    )
  }

  if (error) {
    return (
      <Layout style={{ minHeight: '100vh' }}>
        <Content style={{ padding: '24px' }}>
          <Alert
            message="Ошибка"
            description={error}
            type="error"
            showIcon
            action={
              <Button onClick={() => navigate('/')}>
                Вернуться на главную
              </Button>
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
          <Title level={4} style={{ margin: 0 }}>Результаты сверки</Title>
        </Space>
        <Button
          type="primary"
          icon={<DownloadOutlined />}
          onClick={handleDownload}
        >
          Скачать Excel
        </Button>
      </Header>
      <Content style={{ padding: '24px' }}>
        <Space direction="vertical" size="large" style={{ width: '100%' }}>
          <div>
            <Text type="secondary">Job ID: {jobId}</Text>
            <br />
            <Text type="secondary">
              Создано: {new Date(jobData.created_at).toLocaleString('ru-RU')}
            </Text>
          </div>

          <SummaryDashboard metrics={jobData.metrics} />

          <Divider />

          {jobData.anomalies_count > 0 && (
            <>
              <AnomalyAlerts anomalies={jobData.anomalies || []} />
              <Divider />
            </>
          )}

          <Row gutter={[16, 16]}>
            <Col xs={24} lg={12}>
              <StatusChart metrics={jobData.metrics} />
            </Col>
            <Col xs={24} lg={12}>
              {jobData.metrics?.mismatches_by_type && (
                <MismatchByTypeChart mismatches_by_type={jobData.metrics.mismatches_by_type} />
              )}
            </Col>
          </Row>

          {jobData.metrics?.mismatches_by_merchant && (
            <Row gutter={[16, 16]}>
              <Col span={24}>
                <MismatchByMerchantChart mismatches_by_merchant={jobData.metrics.mismatches_by_merchant} />
              </Col>
            </Row>
          )}

          <Divider />

          <MismatchTable jobId={jobId} />
        </Space>
      </Content>
    </Layout>
  )
}

export default ResultPage