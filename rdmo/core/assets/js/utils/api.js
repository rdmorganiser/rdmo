// encode an object as a url query string, arrays are encoded as repeated keys,
// e.g. { search: 'a b', id: [1, 2] } becomes search=a%20b&id=1&id=2
const encodeParams = params => {
  return Object.entries(params).map(item => {
    const [key, value] = item

    if (Array.isArray(value)) {
      return value.map(v => {
        return encodeURIComponent(key) + '=' + encodeURIComponent(v)
      }).join('&')
    } else {
      return encodeURIComponent(key) + '=' + encodeURIComponent(value)
    }
  }).join('&')
}

// decode a url query string to an object, repeated keys are decoded as arrays (the reverse of encodeParams),
// e.g. ?search=a%20b&id=1&id=2 becomes { search: 'a b', id: ['1', '2'] }
const decodeParams = search => {
  const searchParams = new URLSearchParams(search)

  return Object.fromEntries([...new Set(searchParams.keys())].map(key => {
    const values = searchParams.getAll(key)
    return [key, values.length > 1 ? values : values[0]]
  }))
}

// get the file name from a Content-Disposition header, as created by django.utils.http.content_disposition_header:
// non-ascii names are percent-encoded in filename*=utf-8''..., other names are quoted (with escaped quotes)
const getFilename = (contentDisposition) => {
  const encoded = contentDisposition?.match(/filename\*=(?:utf-8'')?([^;]+)/i)?.[1]
  if (encoded) {
    return decodeURIComponent(encoded)
  }

  const quoted = contentDisposition?.match(/filename="((?:[^"\\]|\\.)*)"/)?.[1]
  if (quoted) {
    return quoted.replace(/\\(.)/g, '$1')
  }

  return contentDisposition?.match(/filename=([^;]+)/)?.[1]?.trim() ?? 'download'
}

// follow the redirect_url from the response of an api call, e.g. when a plugin needs to redirect to an
// external service for an OAuth authorization, returns true if the browser is redirected
const handleRedirect = (redirectUrl) => {
  if (redirectUrl) {
    window.location.href = redirectUrl
    return true
  }
  return false
}

export { decodeParams, encodeParams, getFilename, handleRedirect }
