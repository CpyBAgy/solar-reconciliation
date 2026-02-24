import { Layout, Typography, Spin } from 'antd'
import { useParams } from 'react-router-dom'

const { Content } = Layout
const { Title } = Typography

function ResultPage() {
  const { jobId } = useParams()

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Content style={{ padding: '24px' }}>
        <Title level={2}>Результаты сверки</Title>
        <div style={{ textAlign: 'center', padding: '48px' }}>
          <Spin size="large" />
          <p>Job ID: {jobId}</p>
          <p>Страница будет реализована на Этапе 13</p>
        </div>
      </Content>
    </Layout>
  )
}

export default ResultPage