import React from 'react'
import PropTypes from 'prop-types'

import { Modal } from 'rdmo/core/assets/js/components'
import { getErrorMessages } from 'rdmo/core/assets/js/utils/errors'

import Dropzone from 'rdmo/core/assets/js/components/Dropzone'

import { combineUploadAccept } from '../utils/transfer'

const UploadModal = ({ show, uploadImports, uploadError, onUpload, onClose }) => (
  <Modal show={show} size="md" title={gettext('Import')} onClose={onClose}>
    <p className="text-muted mb-3">
      {gettext('Import from a file, which is uploaded from your computer.')}
    </p>
    <Dropzone
      label={gettext('Drop or select a file')}
      acceptedTypes={combineUploadAccept(uploadImports)}
      onDrop={onUpload}
    />
    {
      getErrorMessages(uploadError).map((message, index) => (
        <div key={index} className="alert alert-danger mt-2 mb-0">{message}</div>
      ))
    }
  </Modal>
)

UploadModal.propTypes = {
  show: PropTypes.bool.isRequired,
  uploadImports: PropTypes.array.isRequired,
  uploadError: PropTypes.object,
  onUpload: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired
}

export default UploadModal
