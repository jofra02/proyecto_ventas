/**
 * Domain status constants — single source of truth for state machine values.
 * Backend authoritative enums live in:
 *   - sales/domain/models.py (SaleStatus)
 *   - invoicing/domain/models.py (DocumentStatus)
 *   - picking/domain/models.py (PickTaskStatus)
 *   - picking/api/v1/router.py (ScanResponse.status)
 * Keep these in sync.
 */

export const SaleStatus = Object.freeze({
    DRAFT: 'DRAFT',
    CONFIRMED: 'CONFIRMED',
    CANCELLED: 'CANCELLED',
});

export const DocumentStatus = Object.freeze({
    DRAFT: 'DRAFT',
    ISSUED: 'ISSUED',
    VOID: 'VOID',
});

export const PickTaskStatus = Object.freeze({
    PENDING: 'PENDING',
    IN_PROGRESS: 'IN_PROGRESS',
    COMPLETED: 'COMPLETED',
});

export const ScanResult = Object.freeze({
    MATCH: 'MATCH',
    MISMATCH: 'MISMATCH',
    NOT_FOUND: 'NOT_FOUND',
});

/** Maps a SaleStatus to a StatusBadge type. */
export const getSaleStatusBadgeType = (status) => {
    switch (status) {
        case SaleStatus.CONFIRMED: return 'success';
        case SaleStatus.CANCELLED: return 'error';
        case SaleStatus.DRAFT: return 'warning';
        default: return 'info';
    }
};

/** Maps a DocumentStatus to a StatusBadge type. */
export const getDocumentStatusBadgeType = (status) => {
    switch (status) {
        case DocumentStatus.ISSUED: return 'success';
        case DocumentStatus.VOID: return 'error';
        case DocumentStatus.DRAFT: return 'warning';
        default: return 'info';
    }
};

/** Maps a PickTaskStatus to a StatusBadge type. */
export const getPickTaskStatusBadgeType = (status) => {
    switch (status) {
        case PickTaskStatus.PENDING: return 'warning';
        case PickTaskStatus.IN_PROGRESS: return 'info';
        case PickTaskStatus.COMPLETED: return 'success';
        default: return 'info';
    }
};
