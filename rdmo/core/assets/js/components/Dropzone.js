import React,  { useState } from 'react'
import PropTypes from 'prop-types'
import { useDropzone } from 'react-dropzone'
import classNames from 'classnames'

const Dropzone = ({ label, activeLabel, acceptedTypes, disabled = false, inputProps = {}, onDrop }) => {
  const [errorMessage, setErrorMessage] = useState('')

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    accept: acceptedTypes,
    disabled,
    multiple: false,
    onDrop: (acceptedFiles, rejectedFiles) => {
      if (rejectedFiles.some(({ errors }) => errors.some(({ code }) => code === 'too-many-files'))) {
        // react-dropzone accepts the first file and rejects only the surplus,
        // but we reject the whole drop if more than one file was dropped
        setErrorMessage(gettext('Please select only one file.'))
      } else if (rejectedFiles.length > 0) {
        setErrorMessage(interpolate(gettext('%s has an unsupported file type.'), [rejectedFiles[0].file.path]))
      } else if (acceptedFiles.length > 0) {
        onDrop(acceptedFiles[0])
        setErrorMessage('')
      }
    }
  })

  return (
    <>
      <div {...getRootProps({className: classNames('dropzone', {'drag-active': isDragActive, disabled})})} >
        <input {...getInputProps(inputProps)} />
        {
          isDragActive ? (
            <div>
              {activeLabel || gettext('Drop the file here ...')}
            </div>
          ) : (
            <div>
              {label || gettext('Drag and drop a file here or click to select one')}
            </div>
          )
        }
      </div>
      {
        errorMessage && (
          <ul className="list-unstyled mt-2 mb-0">
            <li className="text-danger">{errorMessage}</li>
          </ul>
        )
      }
    </>
  )
}

Dropzone.propTypes = {
  label: PropTypes.oneOfType([PropTypes.node, PropTypes.string]),
  activeLabel: PropTypes.oneOfType([PropTypes.node, PropTypes.string]),
  acceptedTypes: PropTypes.object,
  disabled: PropTypes.bool,
  inputProps: PropTypes.object,
  onDrop: PropTypes.func.isRequired,
}

export default Dropzone
