import React from 'react'
import PropTypes from 'prop-types'
import ReactDiffViewer, { DiffMethod } from 'react-diff-viewer-continued'
import classNames from 'classnames'

const styles = {
  variables: {
    light: {
      diffViewerBackground: 'var(--rdmo-diff-bg)',
      addedBackground: 'var(--rdmo-diff-added-bg)',
      removedBackground: 'var(--rdmo-diff-removed-bg)',
      changedBackground: 'var(--rdmo-diff-bg)',
      gutterBackground: 'var(--rdmo-diff-bg)',
      wordAddedBackground: 'var(--rdmo-diff-word-added-bg)',
      wordRemovedBackground: 'var(--rdmo-diff-word-removed-bg)'
    }
  },
  diffContainer: {
    minWidth: '100%',
    maxWidth: '100%',
    width: '100%'
  },
  contentText: {
    lineHeight: '1.6em',
    overflowWrap: 'anywhere',
    wordBreak: 'break-word'
  }
}

const DiffViewer = ({ oldValue = '', newValue = '', compareMethod = DiffMethod.CHARS, className }) => (
  <div className={classNames('diff-viewer', className)}>
    <ReactDiffViewer
      styles={styles}
      oldValue={oldValue}
      newValue={newValue}
      compareMethod={compareMethod}
      splitView={false}
      hideLineNumbers={true}
      hideSummary={true}
      showDiffOnly={false}
      disableWorker={true}
    />
  </div>
)

DiffViewer.propTypes = {
  oldValue: PropTypes.string,
  newValue: PropTypes.string,
  compareMethod: PropTypes.string,
  className: PropTypes.string
}

export default DiffViewer
