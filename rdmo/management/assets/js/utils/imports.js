// an element is changed if it was created or if it was updated and its fields changed
const isChanged = (element) => (element.updated && element.changed) || element.created

// computes which options would change something for the given key ('import' or 'show'),
// the other options are disabled
const getOptions = (elements, key) => {
  const changed = elements.filter(isChanged)
  const unchanged = elements.filter(element => !isChanged(element))

  // the "changed" options are only useful if there are changed and unchanged elements,
  // otherwise they do the same as the "all" options
  const both = changed.length > 0 && unchanged.length > 0

  return {
    // setting the value for all elements
    allTrue: elements.some(element => !element[key]),
    allFalse: elements.some(element => element[key]),
    // setting the value for the changed elements and unsetting it for the unchanged ones
    changedTrue: both && (changed.some(element => !element[key]) || unchanged.some(element => element[key])),
    // unsetting the value for the changed elements, while some unchanged elements keep it
    changedFalse: both && changed.some(element => element[key]) && unchanged.some(element => element[key])
  }
}

export { getOptions, isChanged }
