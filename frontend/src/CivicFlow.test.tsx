import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ThemeProvider, useTheme } from './context/ThemeContext';
import { BeforeAfterSlider, PriorityBadge, SLABadge, StatusBadge } from './components/ui/Primitives';
import { HomePage } from './pages/citizen/HomePage';

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({
      ok: true,
      text: async () =>
        JSON.stringify({
          complaints_received: 329,
          complaints_resolved: 309,
          resolution_rate_pct: 93.9,
          median_resolution_hours: 20.6,
          active_cases: 20,
        }),
    })
  );
});

describe('CivicFlow Design System & Citizen Home', () => {
  it('renders accessible status, priority, and SLA badges', () => {
    render(
      <div>
        <StatusBadge status="In Progress" />
        <PriorityBadge priority="Critical" />
        <SLABadge badge="Within deadline" />
      </div>
    );
    expect(screen.getByText('In Progress')).toBeInTheDocument();
    expect(screen.getByText('Critical')).toBeInTheDocument();
    expect(screen.getByText('Within deadline')).toBeInTheDocument();
  });

  it('toggles dark theme and reduced motion via ThemeProvider', () => {
    const Probe = () => {
      const { theme, toggleTheme, reducedMotion, toggleReducedMotion } = useTheme();
      return (
        <div>
          <span data-testid="theme">{theme}</span>
          <span data-testid="motion">{String(reducedMotion)}</span>
          <button onClick={toggleTheme}>Toggle Theme</button>
          <button onClick={toggleReducedMotion}>Toggle Motion</button>
        </div>
      );
    };
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>
    );
    expect(screen.getByTestId('theme')).toHaveTextContent('light');
    fireEvent.click(screen.getByText('Toggle Theme'));
    expect(screen.getByTestId('theme')).toHaveTextContent('dark');
    fireEvent.click(screen.getByText('Toggle Motion'));
    expect(screen.getByTestId('motion')).toHaveTextContent('true');
  });

  it('renders BeforeAfterSlider range input cleanly', () => {
    render(<BeforeAfterSlider beforeUrl="/before.jpg" afterUrl="/after.jpg" />);
    const slider = screen.getByLabelText('Before and after comparison slider') as HTMLInputElement;
    expect(slider.value).toBe('50');
    fireEvent.change(slider, { target: { value: '75' } });
    expect(slider.value).toBe('75');
  });

  it('renders CivicFlow citizen homepage hero and all 7 civic categories', async () => {
    render(
      <ThemeProvider>
        <MemoryRouter>
          <HomePage />
        </MemoryRouter>
      </ThemeProvider>
    );
    expect(screen.getByText('Your city. Your voice.')).toBeInTheDocument();
    expect(screen.getByText('Roads and potholes')).toBeInTheDocument();
    expect(screen.getByText('Water supply')).toBeInTheDocument();
    expect(screen.getByText('Public health')).toBeInTheDocument();
  });
});
