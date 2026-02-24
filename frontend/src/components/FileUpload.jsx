import { Upload, message } from 'antd'
import { InboxOutlined } from '@ant-design/icons'

const { Dragger } = Upload

function FileUpload({ value, onChange, label }) {
  const props = {
    name: 'file',
    multiple: false,
    maxCount: 1,
    accept: '.csv',
    beforeUpload: (file) => {
      const isCSV = file.name.endsWith('.csv')
      if (!isCSV) {
        message.warning('Рекомендуется загружать только CSV файлы')
      }

      if (onChange) {
        onChange(file)
      }

      return false
    },
    onRemove: () => {
      if (onChange) {
        onChange(null)
      }
    },
    fileList: value ? [{
      uid: value.uid || '-1',
      name: value.name,
      status: 'done',
    }] : [],
  }

  return (
    <Dragger {...props}>
      <p className="ant-upload-drag-icon">
        <InboxOutlined />
      </p>
      <p className="ant-upload-text">{label || 'Нажмите или перетащите файл'}</p>
      <p className="ant-upload-hint">
        Поддерживаются CSV файлы
      </p>
    </Dragger>
  )
}

export default FileUpload