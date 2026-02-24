import { Layout, Typography, Button } from 'antd'
import { useNavigate } from 'react-router-dom'
import { ArrowLeftOutlined } from '@ant-design/icons'

const { Header, Content } = Layout
const { Title } = Typography

function HistoryPage() {
  const navigate = useNavigate()

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Header style={{ background: '#fff', padding: '0 24px' }}>
        <Button
          icon={<ArrowLeftOutlined />}
          onClick={() => navigate('/')}
          style={{ marginTop: '16px' }}
        >
          Назад
        </Button>
      </Header>
      <Content style={{ padding: '24px' }}>
        <Title level={2}>История сверок</Title>
        <p>Страница будет реализована на Этапе 14</p>
      </Content>
    </Layout>
  )
}

export default HistoryPage