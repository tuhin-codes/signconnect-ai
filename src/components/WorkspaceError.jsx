import { Component } from 'react'

export default class WorkspaceError extends Component {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (this.state.failed) {
      return <p role="alert">This workspace could not load. Choose another mode or reload the page to retry.</p>
    }
    return this.props.children
  }
}
