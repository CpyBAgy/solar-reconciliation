import { useState, useEffect } from 'react'
import { Table, Card, Tag, Alert } from 'antd'
import { reconciliationAPI } from '../api/client'

const STATUS_COLORS = {
  matched: 'success',
  mismatched: 'error',
  missing_in_target: 'warning',
  missing_in_source: 'warning',
}

const STATUS_LABELS = {
  matched: 'Сопоставлено',
  mismatched: 'Расхождение',
  missing_in_target: 'Отсутствует в B',
  missing_in_source: 'Отсутствует в A',
}

function MismatchTable({ jobId }) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [data, setData] = useState([])
  const [pagination, setPagination] = useState({
    current: 1,
    pageSize: 50,
    total: 0,
  })

  const fetchMismatches = async (page, pageSize) => {
    setLoading(true)
    setError(null)
    try {
      const result = await reconciliationAPI.getMismatches(jobId, page, pageSize)
      setData(result.items)
      setPagination({
        current: result.page,
        pageSize: result.page_size,
        total: result.total,
      })
    } catch (err) {
      setError(err.message || 'Ошибка при загрузке расхождений')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (jobId) {
      fetchMismatches(1, 50)
    }
  }, [jobId])

  const handleTableChange = (newPagination) => {
    fetchMismatches(newPagination.current, newPagination.pageSize)
  }

  const columns = [
    {
      title: 'Transaction ID',
      dataIndex: ['source_transaction', 'transaction_id'],
      key: 'transaction_id',
      width: 150,
    },
    {
      title: 'Статус',
      dataIndex: 'status',
      key: 'status',
      width: 150,
      render: (status) => (
        <Tag color={STATUS_COLORS[status]}>{STATUS_LABELS[status] || status}</Tag>
      ),
    },
    {
      title: 'Мерчант',
      dataIndex: ['source_transaction', 'merchant_name'],
      key: 'merchant',
      width: 200,
    },
    {
      title: 'Сумма (A)',
      dataIndex: ['source_transaction', 'amount'],
      key: 'amount_source',
      width: 120,
      render: (amount, record) => record.source_transaction ? `${amount} ${record.source_transaction.currency}` : '-',
    },
    {
      title: 'Сумма (B)',
      dataIndex: ['target_transaction', 'amount'],
      key: 'amount_target',
      width: 120,
      render: (amount, record) => record.target_transaction ? `${amount} ${record.target_transaction.currency}` : '-',
    },
    {
      title: 'Расхождения',
      dataIndex: 'mismatches',
      key: 'mismatches',
      render: (mismatches) => (
        <div>
          {mismatches && mismatches.length > 0 ? (
            mismatches.map((m, idx) => (
              <Tag key={idx} color="red" style={{ marginBottom: 4 }}>
                {m.field}: {m.expected} → {m.actual}
              </Tag>
            ))
          ) : '-'}
        </div>
      ),
    },
  ]

  return (
    <Card title={`Расхождения (${pagination.total})`}>
      {error && (
        <Alert
          message="Ошибка"
          description={error}
          type="error"
          showIcon
          closable
          onClose={() => setError(null)}
          style={{ marginBottom: 16 }}
        />
      )}
      <Table
        columns={columns}
        dataSource={data}
        loading={loading}
        pagination={pagination}
        onChange={handleTableChange}
        rowKey={(record) => record.source_transaction?.transaction_id || record.target_transaction?.transaction_id}
        scroll={{ x: 1000 }}
      />
    </Card>
  )
}

export default MismatchTable