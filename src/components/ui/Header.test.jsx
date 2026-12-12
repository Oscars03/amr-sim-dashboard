import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import useAppStore from '../../store/useAppStore';
import Header from './Header';

const open = (path) => render(<MemoryRouter initialEntries={[path]}><Header /></MemoryRouter>);

describe('Header', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    useAppStore.getState().hideNotice(true);
  });
  afterEach(() => vi.useRealTimers());

  it.each(['/create-robot', '/create-world'])('has one Back button on %s that returns to the simulator', (path) => {
    open(path);
    fireEvent.click(screen.getByText('Back'));
    expect(screen.queryByText('Back')).toBeNull();
  });

  it('shows a notice until its time is up', () => {
    open('/');
    act(() => useAppStore.getState().showNotice('danger', 'Collision detected', 2500));
    expect(screen.getByRole('status').textContent).toBe('Collision detected');
    act(() => vi.advanceTimersByTime(2500));
    expect(screen.getByRole('status').textContent).toBe('');
  });

  it('a sticky notice comes back after a timed one that covered it', () => {
    open('/');
    const status = () => screen.getByRole('status').textContent;
    const { showNotice, hideNotice } = useAppStore.getState();
    act(() => showNotice('danger', 'Port 3001 is used', 0));
    act(() => showNotice('success', 'App is up to date.', 4000));
    expect(status()).toBe('App is up to date.');
    act(() => vi.advanceTimersByTime(4000));
    expect(status()).toBe('Port 3001 is used');
    act(() => showNotice('info', 'Camera', 2000));
    act(() => hideNotice());
    expect(status()).toBe('Port 3001 is used');
    act(() => showNotice('info', 'Camera', 2000));
    act(() => hideNotice(true));
    expect(status()).toBe('');
  });

  it('a new notice gets its full time, and ms = 0 stays until dismissed', () => {
    open('/');
    act(() => useAppStore.getState().showNotice('info', 'first', 1000));
    act(() => vi.advanceTimersByTime(900));
    act(() => useAppStore.getState().showNotice('warn', 'second', 0));
    act(() => vi.advanceTimersByTime(60 * 60 * 1000));
    expect(screen.getByRole('status').textContent).toBe('second');
    fireEvent.click(screen.getByTitle('Dismiss'));
    expect(screen.getByRole('status').textContent).toBe('');
  });
});
