import { Layout, Typography, Card, Button } from 'antd'
import { HistoryOutlined } from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import ReconciliationForm from '../components/ReconciliationForm'

const { Header, Content } = Layout
const { Title } = Typography

function ReconcilePage() {
  const navigate = useNavigate()

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Header style={{ background: '#fff', padding: '0 24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Title level={3} style={{ margin: 0 }}>Solar Reconciliation</Title>
        <Button
          icon={<HistoryOutlined />}
          onClick={() => navigate('/history')}
        >
          История
        </Button>
      </Header>
      <Content style={{ padding: '24px' }}>
        <div style={{ maxWidth: '800px', margin: '0 auto' }}>
          <Card title="Новая сверка">
            <ReconciliationForm />
          </Card>
        </div>
      </Content>
    </Layout>
  )
}

export default ReconcilePage