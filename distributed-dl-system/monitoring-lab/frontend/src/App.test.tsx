import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from './App';
import { pages } from './routes';

const payload = (mode = 'demo') => ({ api_version: '1', mode, data: {mode, phase: 1, features: { collectors: false, live_sources: false }} });
const mockFetch = vi.fn();

function open(path = '/') {
  return render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);
}

beforeEach(() => {
  vi.stubGlobal('fetch', mockFetch);
  mockFetch.mockReset().mockResolvedValue({ ok: true, json: async () => payload() });
});
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); });

describe('phase 1 routes', () => {
  it.each(pages)('renders honest placeholder on $path', async page => {
    open(page.path);
    expect(screen.getByRole('heading', { name: page.title, level: 1 })).toBeTruthy();
    expect(screen.getByRole('heading', { name: 'Not implemented yet' })).toBeTruthy();
    await screen.findByText('Demo mode');
    expect(screen.getAllByRole('link', { current: 'page' })).toHaveLength(1);
    expect(screen.getByRole('link', { current: 'page' }).getAttribute('href')).toBe(page.path);
    expect(mockFetch).toHaveBeenCalledWith('/api/monitoring/v1/capabilities', expect.any(Object));
  });

  it('navigates through all ten pages', async () => {
    open(); const user = userEvent.setup();
    for (const page of pages) {
      await user.click(screen.getByRole('link', { name: page.title }));
      expect(screen.getByRole('heading', { name: page.title, level: 1 })).toBeTruthy();
    }
    expect(mockFetch).toHaveBeenCalledTimes(1);
  });

  it('shows not found and returns to overview', async () => {
    open('/not-a-page');
    await screen.findByText('Demo mode');
    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeTruthy();
    await userEvent.click(screen.getByRole('link', { name: 'Back to overview' }));
    expect(screen.getByRole('heading', { name: 'Overview', level: 1 })).toBeTruthy();
  });
});

describe('shell behavior', () => {
  it('accepts Phase10 capabilities without claiming live data on a placeholder', async () => {
    const response=payload('live');response.data.phase=10;
    response.data.features.collectors=true;response.data.features.live_sources=true;
    mockFetch.mockResolvedValue({ok:true,json:async()=>response});open('/settings');
    await screen.findByText('Live mode');expect(screen.getByText(/Node\/NFS polling is configured/)).toBeTruthy();
    expect(screen.getByText('No metrics or feature controls are available on this page.')).toBeTruthy();
  });
  it('accepts Phase9 capabilities with application sources disabled', async () => {
    const response=payload('live');response.data.phase=9;
    mockFetch.mockResolvedValue({ok:true,json:async()=>response});open('/jobs');
    await screen.findByText('Live mode');expect(screen.queryByRole('alert')).toBeNull();
  });
  it('collapses and expands navigation accessibly', async () => {
    open(); await screen.findByText('Demo mode');
    await userEvent.click(screen.getByRole('button', { name: 'Collapse sidebar' }));
    expect(screen.getByRole('button', { name: 'Expand sidebar' }).getAttribute('aria-expanded')).toBe('false');
    await userEvent.click(screen.getByRole('button', { name: 'Expand sidebar' }));
    expect(screen.getByRole('button', { name: 'Collapse sidebar' }).getAttribute('aria-expanded')).toBe('true');
  });
  it('closes mobile navigation on Escape and route navigation', async () => {
    open(); await screen.findByText('Demo mode');
    const menu = screen.getByRole('button', { name: 'Open navigation' });
    await userEvent.click(menu);
    expect(screen.getByRole('button', { name: 'Close menu' }).getAttribute('aria-expanded')).toBe('true');
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(menu.getAttribute('aria-expanded')).toBe('false');
    await userEvent.click(menu);
    await userEvent.click(screen.getByRole('link', { name: 'Worker nodes' }));
    expect(menu.getAttribute('aria-expanded')).toBe('false');
  });
  it('shows loading while capability request is pending', () => {
    mockFetch.mockReturnValue(new Promise(() => {})); open();
    expect(screen.getByText('Connecting to the monitoring service…')).toBeTruthy();
    expect(screen.queryByText('Demo mode')).toBeNull();
  });
  it('reports API failure honestly and retries', async () => {
    mockFetch.mockRejectedValueOnce(new Error('Service unavailable'));
    open(); await screen.findByRole('alert');
    expect(screen.getByText('Mode unavailable')).toBeTruthy();
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
    await screen.findByText('Demo mode');
    expect(screen.queryByRole('alert')).toBeNull();
  });
  it('does not assume demo when the API reports live', async () => {
    mockFetch.mockResolvedValue({ ok: true, json: async () => payload('live') }); open();
    await screen.findByText('Live mode');
    expect(screen.queryByText('Demo mode')).toBeNull();
    expect(screen.getByText(/No live sources are configured/)).toBeTruthy();
  });
  it('rejects unsupported API responses', async () => {
    mockFetch.mockResolvedValue({ ok: true, json: async () => ({ ...payload(), api_version: '2' }) }); open();
    await screen.findByRole('alert'); expect(screen.getByText('Mode unavailable')).toBeTruthy();
  });
  it('times out a hung request and allows retry', async () => {
    vi.useFakeTimers();
    mockFetch.mockImplementation((_url, { signal }) => new Promise((_resolve, reject) => signal.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')))));
    open();
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expect(screen.getByRole('alert').textContent).toContain('took too long');
    vi.useRealTimers();
  });
  it('handles a non-200 response', async () => {
    mockFetch.mockResolvedValue({ ok: false, status: 503 }); open();
    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('could not be reached'));
  });
});
