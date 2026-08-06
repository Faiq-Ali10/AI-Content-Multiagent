import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, beforeEach } from 'vitest';
import App from './App';

describe('App Component', () => {
  beforeEach(() => {
    sessionStorage.clear();
  });

  it('renders the topbar brand and title correctly', () => {
    render(<App />);
    expect(screen.getByText('AI Creative Studio')).toBeInTheDocument();
    expect(screen.getByText(/Dottie/i)).toBeInTheDocument();
  });

  it('renders empty state initial prompt when chat history is empty', () => {
    render(<App />);
    expect(screen.getByText('What can I create for you?')).toBeInTheDocument();
    expect(screen.getByText('Planner')).toBeInTheDocument();
  });

  it('renders the input bar and updates value when typing', () => {
    render(<App />);
    const input = screen.getByPlaceholderText('Ask anything or generate media…');
    expect(input).toBeInTheDocument();

    fireEvent.change(input, { target: { value: 'Create a video about space' } });
    expect(input.value).toBe('Create a video about space');
  });
});
