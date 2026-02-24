import { useState } from 'react'
import { Form, Select, Button, Space, message } from 'antd'
import { useNavigate } from 'react-router-dom'
import FileUpload from './FileUpload'
import { reconciliationAPI } from '../api/client'

const { Option } = Select

function ReconciliationForm() {
  const [loading, setLoading] = useState(false)
  const [sourceA, setSourceA] = useState(null)
  const [sourceB, setSourceB] = useState(null)
  const [strategy, setStrategy] = useState('strict')
  const navigate = useNavigate()

  const handleSubmit = async () => {
    if (!sourceA || !sourceB) {
      message.error('Пожалуйста, загрузите оба файла')
      return
    }

    setLoading(true)

    try {
      const result = await reconciliationAPI.reconcile(sourceA, sourceB, strategy)
      message.success('Сверка завершена успешно')
      navigate(`/result/${result.job_id}`)
    } catch (error) {
      message.error(error.response?.data?.detail || 'Ошибка при выполнении сверки')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Form layout="vertical">
      <Form.Item label="Источник A (Processing)" required>
        <FileUpload
          value={sourceA}
          onChange={setSourceA}
          label="Загрузите CSV файл источника A"
        />
      </Form.Item>

      <Form.Item label="Источник B (Payment System)" required>
        <FileUpload
          value={sourceB}
          onChange={setSourceB}
          label="Загрузите CSV файл источника B"
        />
      </Form.Item>

      <Form.Item label="Стратегия сопоставления">
        <Select value={strategy} onChange={setStrategy}>
          <Option value="strict">Строгая (Strict)</Option>
          <Option value="fuzzy">Нечёткая (Fuzzy)</Option>
        </Select>
      </Form.Item>

      <Form.Item>
        <Space>
          <Button
            type="primary"
            onClick={handleSubmit}
            loading={loading}
            disabled={!sourceA || !sourceB}
          >
            Запустить сверку
          </Button>
        </Space>
      </Form.Item>
    </Form>
  )
}

export default ReconciliationForm