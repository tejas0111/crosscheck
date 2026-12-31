// Crosscheck GitHub Pages API base + fetch / EventSource wrappers.
// When served from GitHub Pages (tejas0111.github.io), routes all API calls
// to the Railway backend. On localhost or other hosts, stays relative/same-origin.
// This file must be loaded BEFORE console.js, verifier.js, runs.js, etc.

(function () {
  // Determine the API base URL once at load time.
  // If the hostname matches the GitHub Pages domain, point at the Railway backend.
  // Otherwise keep it empty so all calls stay relative (same-origin).
  var apiBase = '';
  if (location.hostname === 'tejas0111.github.io') {
    apiBase = 'https://crosscheck-production-0a59deea.up.railway.app';
  }
  window.CROSSCHECK_API_BASE = apiBase;

  // ---- window.crosscheckApiUrl(path) ----
  // Accepts a path that may be relative (/api/...) or absolute. If path starts
  // with '/api/' it is prefixed with the base; otherwise returned as-is.
  window.crosscheckApiUrl = function crosscheckApiUrl(path) {
    if (!path) return path;
    // If already an absolute URL or not starting with /api/, return as-is.
    if (path.startsWith('http://') || path.startsWith('https://')) return path;
    if (path.startsWith('/api/')) {
      if (apiBase) return apiBase + path;
      return path; // relative same-origin
    }
    // For any other path (e.g. /api/runs/xxx) still prefix if base set.
    if (path.startsWith('/')) {
      if (apiBase) return apiBase + path;
      return path;
    }
    return path;
  };

  // ---- wrap window.fetch ----
  var _nativeFetch = window.fetch;
  window.fetch = function fetchWrapper(input, init) {
    // Normalize input to a Request if it isn't already.
    var url = typeof input === 'string' ? input : input.url;
    // If the URL starts with /api/ and we have a base, prefix it.
    if (typeof url === 'string' && url.startsWith('/api/') && apiBase) {
      // Construct a new url with the base prepended.
      var newUrl = apiBase + url;
      // Create a new Request with the updated URL, preserving init.
      var request = new Request(newUrl, init);
      return _nativeFetch(request);
    }
    // Also handle if init has a url property that starts with /api/
    if (init && init.method && init.url && init.url.startsWith('/api/') && apiBase) {
      var newUrl = apiBase + init.url;
      var request = new Request(newUrl, {
        method: init.method,
        headers: init.headers,
        body: init.body,
        credentials: init.credentials,
        signal: init.signal,
      });
      return _nativeFetch(request);
    }
    return _nativeFetch.apply(this, arguments);
  };

  // ---- wrap EventSource constructor ----
  // The EventSource constructor takes a URL string. If it starts with /api/,
  // prefix with the base URL.
  var _nativeEventSource = window.EventSource;
  window.EventSource = function EventSourceWrapper(url, eventInitDict) {
    // Normalize url to string if it isn't already.
    var sourceUrl = typeof url === 'string' ? url : url.href || '';
    if (sourceUrl.startsWith('/api/') && apiBase) {
      url = new _nativeEventSource(apiBase + sourceUrl, eventInitDict);
    } else {
      url = new _nativeEventSource(sourceUrl, eventInitDict);
    }
    return url;
  };
  // Keep a reference for instanceof checks etc.
  window.EventSource.EventSource = _nativeEventSource;
})();