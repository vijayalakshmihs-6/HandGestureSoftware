import '@testing-library/jest-dom/vitest';
import { configure } from '@testing-library/react';

// Lazy pages and chained requests can take longer than the 1 s default on a busy CI machine.
configure({ asyncUtilTimeout: 4000 });
