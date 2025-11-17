<template>
  <div id="app" class="app">
    <div class="header">
      <div class="search-container">
        <input
          v-model="searchQuery"
          @keyup.enter="performSearch"
          type="text"
          class="search-input"
          placeholder="Search emails..."
        />
        <button @click="performSearch" class="search-button">Search</button>
      </div>
    </div>

    <div class="container">
      <div class="email-list">
        <div v-if="emails.length > 0" class="results-count">
          {{ emails.length }} email{{ emails.length !== 1 ? 's' : '' }}
        </div>

        <div v-if="loading" class="loading">
          <div class="spinner"></div>
          Searching...
        </div>

        <div v-else-if="emails.length === 0" class="no-results">
          {{ searchPerformed ? 'No emails found' : 'Enter a search query to begin' }}
        </div>

        <div v-else>
          <div
            v-for="email in emails"
            :key="email.id"
            @click="selectEmail(email)"
            :class="['email-item', { active: selectedEmail && selectedEmail.id === email.id }]"
          >
            <div class="email-item-header">
              <div class="email-item-from">{{ extractName(email.from) }}</div>
              <div class="email-item-date">{{ formatDate(email.date) }}</div>
            </div>
            <div class="email-item-subject">{{ email.subject }}</div>
            <div class="email-item-preview">{{ email.content.substring(0, 100) }}</div>
          </div>
        </div>
      </div>

      <div class="email-content">
        <div v-if="!selectedEmail" class="email-empty">
          Select an email to view
        </div>
        <template v-else>
          <div class="email-header">
            <div class="email-subject">{{ selectedEmail.subject }}</div>
            <div class="email-meta">
              <div class="email-meta-label">From:</div>
              <div class="email-meta-value">{{ selectedEmail.from }}</div>

              <div class="email-meta-label">To:</div>
              <div class="email-meta-value">{{ selectedEmail.to || '—' }}</div>

              <div v-if="selectedEmail.cc" class="email-meta-label">Cc:</div>
              <div v-if="selectedEmail.cc" class="email-meta-value">{{ selectedEmail.cc }}</div>

              <div class="email-meta-label">Date:</div>
              <div class="email-meta-value">{{ selectedEmail.date_str }}</div>
            </div>
          </div>
          <div class="email-body" :class="{ 'html-content': isHtmlContent(selectedEmail.content) }">
            <iframe
              v-if="isHtmlContent(selectedEmail.content)"
              :key="selectedEmail.id"
              class="email-iframe"
              :srcdoc="getIframeSrcdoc(selectedEmail.content)"
              sandbox="allow-same-origin"
            ></iframe>
            <div v-else>{{ selectedEmail.content }}</div>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<script>
export default {
  data() {
    return {
      searchQuery: '',
      emails: [],
      selectedEmail: null,
      loading: false,
      searchPerformed: false,
      offset: 0,
      limit: 50,
      totalResults: 0,
      isLoadingMore: false,
    };
  },
  methods: {
    async performSearch() {
      if (!this.searchQuery.trim()) {
        this.emails = [];
        this.offset = 0;
        this.totalResults = 0;
        return;
      }

      this.loading = true;
      this.searchPerformed = true;
      this.offset = 0;
      this.emails = [];

      try {
        const response = await fetch('/api/search', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            query: this.searchQuery,
            limit: this.limit,
          }),
        });

        if (!response.ok) {
          throw new Error('Search failed');
        }

        const data = await response.json();
        this.emails = data.hits;
        this.totalResults = data.total;
        this.offset = this.limit;
        this.selectedEmail = null;
      } catch (error) {
        console.error('Search error:', error);
        alert('Error performing search: ' + error.message);
      } finally {
        this.loading = false;
      }
    },
    selectEmail(email) {
      this.selectedEmail = email;
    },
    async loadMore() {
      if (this.isLoadingMore || this.loading) return;
      if (this.offset >= this.totalResults) return;
      if (!this.searchQuery.trim()) return;

      this.isLoadingMore = true;

      try {
        const response = await fetch('/api/search', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            query: this.searchQuery,
            limit: this.limit,
            offset: this.offset,
          }),
        });

        if (!response.ok) {
          throw new Error('Failed to load more emails');
        }

        const data = await response.json();
        this.emails.push(...data.hits);
        this.offset += this.limit;
      } catch (error) {
        console.error('Load more error:', error);
      } finally {
        this.isLoadingMore = false;
      }
    },
    handleScroll(event) {
      const element = event.target;
      // Check if scrolled near bottom (within 200px)
      if (element.scrollHeight - element.scrollTop - element.clientHeight < 200) {
        this.loadMore();
      }
    },
    extractName(emailAddr) {
      if (!emailAddr) return 'Unknown';
      // Try to extract name from "Name <email@domain.com>" format
      const match = emailAddr.match(/^([^<]+)\s*<[^>]+>$|^([^@]+)@/);
      if (match && (match[1] || match[2])) {
        return (match[1] || match[2]).trim();
      }
      return emailAddr.split('@')[0];
    },
    formatDate(dateStr) {
      if (!dateStr) return '—';
      try {
        const date = new Date(dateStr);
        const today = new Date();
        const yesterday = new Date(today);
        yesterday.setDate(yesterday.getDate() - 1);

        if (date.toDateString() === today.toDateString()) {
          return date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
        } else if (date.toDateString() === yesterday.toDateString()) {
          return 'Yesterday';
        } else if (date.getFullYear() === today.getFullYear()) {
          return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
        }
        return date.toLocaleDateString('en-US', { year: '2-digit', month: 'numeric', day: 'numeric' });
      } catch {
        return dateStr;
      }
    },
    isHtmlContent(content) {
      if (!content) return false;
      // Check if content contains HTML tags
      return /<[^>]*>/.test(content);
    },
    getIframeSrcdoc(html) {
      if (!html) return '';

      // Wrap the email HTML in a complete document with safe styles
      return `<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <style>
    * {
      margin: 0;
      padding: 0;
      box-sizing: border-box;
    }
    body {
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
      font-size: 14px;
      line-height: 1.6;
      color: #333;
      padding: 20px;
      background: white;
    }
    img {
      max-width: 100%;
      height: auto;
      display: block;
    }
    a {
      color: #2563eb;
      text-decoration: underline;
    }
    table {
      border-collapse: collapse;
      width: 100%;
      margin: 10px 0;
    }
    table td,
    table th {
      border: 1px solid #ddd;
      padding: 8px;
      text-align: left;
    }
    table th {
      background-color: #f5f5f5;
      font-weight: 600;
    }
    blockquote {
      border-left: 3px solid #ddd;
      margin: 10px 0;
      padding-left: 15px;
      color: #666;
    }
    pre {
      background-color: #f5f5f5;
      padding: 10px;
      border-radius: 4px;
      overflow-x: auto;
    }
    code {
      font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace;
      font-size: 12px;
    }
    hr {
      margin: 20px 0;
      border: none;
      border-top: 1px solid #ddd;
    }
  </style>
</head>
<body>
  ${html}
</body>
</html>`;
    },
  },
  mounted() {
    // Check health on mount
    fetch('/api/health')
      .then((r) => r.json())
      .catch((err) => console.error('Health check failed:', err));

    // Setup infinite scroll
    const emailList = this.$el.querySelector('.email-list');
    if (emailList) {
      emailList.addEventListener('scroll', this.handleScroll);
    }
  },
  beforeUnmount() {
    // Clean up scroll listener
    const emailList = this.$el.querySelector('.email-list');
    if (emailList) {
      emailList.removeEventListener('scroll', this.handleScroll);
    }
  },
};
</script>

<style scoped>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

html,
body {
  height: 100%;
  width: 100%;
}

#app {
  display: flex;
  flex-direction: column;
  height: 100vh;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
  background-color: #f5f5f5;
  overflow: hidden;
}

.header {
  background-color: #ffffff;
  border-bottom: 1px solid #e0e0e0;
  padding: 16px 20px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  flex-shrink: 0;
}

.search-container {
  display: flex;
  gap: 10px;
}

.search-input {
  flex: 1;
  padding: 10px 16px;
  border: 1px solid #d0d0d0;
  border-radius: 4px;
  font-size: 14px;
  transition: border-color 0.2s;
}

.search-input:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.1);
}

.search-button {
  padding: 10px 24px;
  background-color: #2563eb;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-weight: 500;
  transition: background-color 0.2s;
}

.search-button:hover {
  background-color: #1d4ed8;
}

.search-button:active {
  background-color: #1e40af;
}

.container {
  display: flex;
  flex: 1;
  overflow: hidden;
}

.email-list {
  width: 35%;
  border-right: 1px solid #e0e0e0;
  overflow-y: auto;
  background-color: #fafafa;
}

.email-item {
  padding: 12px 16px;
  border-bottom: 1px solid #e0e0e0;
  cursor: pointer;
  transition: background-color 0.15s;
  border-left: 3px solid transparent;
}

.email-item:hover {
  background-color: #f0f0f0;
}

.email-item.active {
  background-color: #e3f2fd;
  border-left-color: #2563eb;
}

.email-item-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 4px;
}

.email-item-from {
  font-weight: 600;
  color: #1a1a1a;
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 13px;
}

.email-item-date {
  color: #666;
  font-size: 12px;
  margin-left: 8px;
  flex-shrink: 0;
}

.email-item-subject {
  color: #1a1a1a;
  font-size: 13px;
  font-weight: 500;
  margin-bottom: 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.email-item-preview {
  color: #666;
  font-size: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.email-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  background-color: #ffffff;
  overflow: hidden;
  min-height: 0;
}

.email-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #999;
  font-size: 16px;
}

.email-header {
  padding: 20px;
  border-bottom: 1px solid #e0e0e0;
  background-color: #fafafa;
  flex-shrink: 0;
}

.email-subject {
  font-size: 20px;
  font-weight: 600;
  margin-bottom: 12px;
  color: #1a1a1a;
}

.email-meta {
  display: grid;
  grid-template-columns: 80px 1fr;
  gap: 12px;
  font-size: 13px;
  color: #666;
}

.email-meta-label {
  font-weight: 600;
  color: #1a1a1a;
}

.email-meta-value {
  word-break: break-all;
  color: #1a1a1a;
}

.email-body {
  flex: 1;
  overflow: hidden;
  font-size: 14px;
  line-height: 1.6;
  color: #333;
  word-wrap: break-word;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.email-body:not(.html-content) {
  white-space: pre-wrap;
  padding: 20px;
  overflow-y: auto;
}

.email-iframe {
  flex: 1;
  width: 100%;
  height: 100%;
  border: none;
  min-height: 0;
}

.loading {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  color: #666;
}

.spinner {
  display: inline-block;
  width: 16px;
  height: 16px;
  border: 2px solid #f3f3f3;
  border-top: 2px solid #2563eb;
  border-radius: 50%;
  animation: spin 1s linear infinite;
  margin-right: 8px;
}

@keyframes spin {
  0% {
    transform: rotate(0deg);
  }
  100% {
    transform: rotate(360deg);
  }
}

.results-count {
  padding: 0 16px;
  font-size: 12px;
  color: #666;
  background-color: #fafafa;
  padding: 8px 16px;
  border-bottom: 1px solid #e0e0e0;
}

.no-results {
  padding: 20px;
  text-align: center;
  color: #999;
  font-size: 14px;
}
</style>

