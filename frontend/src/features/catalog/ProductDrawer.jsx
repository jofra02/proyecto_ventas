import React, { useState, useEffect, useRef } from 'react';
import api from '../../services/api';
import { catalogService } from './services/catalogService';
import { categoryService } from './services/categoryService';
import Drawer from '../../components/common/Drawer';
import { resolveStaticUrl } from '../../utils/staticUrl';
import { useLanguage } from '../../i18n/LanguageContext';
import { useNotification } from '../../context/NotificationContext';
import { Save, PlusCircle, Calculator, Info, Package, AlertCircle, Calendar, Check, ChevronDown, ChevronUp, TrendingUp, Box, ImagePlus, Trash2, Tag } from 'lucide-react';

const ALLOWED_IMAGE_MIME = ['image/jpeg', 'image/png', 'image/webp'];
const MAX_IMAGE_BYTES = 2 * 1024 * 1024;

const ProductDrawer = ({ isOpen, onClose, onRefresh, initialData }) => {
    const { t } = useLanguage();
    const { showNotification } = useNotification();

    // Form State
    const [formData, setFormData] = useState({
        name: '',
        sku: '',
        price: 0,
        cost_price: 0,
        track_expiry: false,
        is_batch_tracked: false,
        is_inventory_tracked: true,
        supplier_ids: [],
        category_ids: [],
        unit_of_measure: 'unit',
        product_type: 'unitary',
        measurement_value: '',
        measurement_unit: '',
        description: ''
    });

    const [packPrice, setPackPrice] = useState('');
    const [packSalesPrice, setPackSalesPrice] = useState(''); // Total Sales Price state
    const [suppliers, setSuppliers] = useState([]);
    const [categories, setCategories] = useState([]);
    const [loading, setLoading] = useState(false);
    const [marginPercent, setMarginPercent] = useState(0);

    // Dropdown state
    const [isSupplierDropdownOpen, setIsSupplierDropdownOpen] = useState(false);
    const [isCategoryDropdownOpen, setIsCategoryDropdownOpen] = useState(false);
    const dropdownRef = useRef(null);
    const categoryDropdownRef = useRef(null);

    // Image state
    const fileInputRef = useRef(null);
    const [pendingImageFile, setPendingImageFile] = useState(null);
    const [imagePreview, setImagePreview] = useState(null); // blob URL for preview
    const [serverImageUrl, setServerImageUrl] = useState(null); // existing URL on edit
    const [removeExistingImage, setRemoveExistingImage] = useState(false);

    const uomOptions = [
        { value: 'unit', label: t('Units (un)'), type: 'unitary' },
        { value: 'kg', label: t('Kilograms (kg)'), type: 'fractional' },
        { value: 'g', label: t('Grams (g)'), type: 'fractional' },
        { value: 'l', label: t('Liters (l)'), type: 'fractional' },
        { value: 'm', label: t('Meters (m)'), type: 'fractional' },
        { value: 'ml', label: t('Milliliters (ml)'), type: 'fractional' },
        { value: 'pack', label: t('Pack / Box'), type: 'pack' },
    ];

    useEffect(() => {
        if (isOpen) {
            api.get('/suppliers/').then(supRes => {
                setSuppliers(supRes.data);
            }).catch(console.error);

            categoryService.list({ is_active: true }).then(setCategories).catch(console.error);

            // Reset image state
            setPendingImageFile(null);
            setImagePreview(null);
            setRemoveExistingImage(false);
            setServerImageUrl(resolveStaticUrl(initialData?.image_url) || null);

            if (initialData) {
                setFormData({
                    name: initialData.name || '',
                    sku: initialData.sku || '',
                    price: initialData.price || 0,
                    cost_price: initialData.cost_price || 0,
                    track_expiry: initialData.track_expiry || false,
                    is_batch_tracked: initialData.is_batch_tracked || false,
                    is_inventory_tracked: initialData.is_inventory_tracked !== undefined ? initialData.is_inventory_tracked : true,
                    supplier_ids: initialData.suppliers ? initialData.suppliers.map(s => s.id) : [],
                    category_ids: initialData.categories ? initialData.categories.map(c => c.id) : [],
                    unit_of_measure: initialData.unit_of_measure || 'unit',
                    product_type: initialData.product_type || 'unitary',
                    measurement_value: initialData.measurement_value || '',
                    measurement_unit: initialData.measurement_unit || '',
                    description: initialData.description || ''
                });

                if (initialData.cost_price > 0 && initialData.price > 0) {
                    const m = ((initialData.price - initialData.cost_price) / initialData.cost_price) * 100;
                    setMarginPercent(m.toFixed(1));
                } else {
                    setMarginPercent(0);
                }

                if (initialData.product_type === 'pack' || (initialData.product_type === 'fractional' && initialData.measurement_value)) {
                    // Populate Total Prices
                    const weight = initialData.measurement_value || 1;
                    setPackPrice((initialData.cost_price * weight).toFixed(2));
                    setPackSalesPrice((initialData.price * weight).toFixed(2));
                } else {
                    setPackPrice('');
                    setPackSalesPrice('');
                }
            } else {
                setFormData({
                    name: '',
                    sku: '',
                    price: 0,
                    cost_price: 0,
                    track_expiry: false,
                    is_batch_tracked: false,
                    is_inventory_tracked: true,
                    supplier_ids: [],
                    category_ids: [],
                    unit_of_measure: 'unit',
                    product_type: 'unitary',
                    measurement_value: '',
                    measurement_unit: '',
                    description: ''
                });
                setPackPrice('');
                setPackSalesPrice('');
                setMarginPercent(0);
            }
        }
    }, [isOpen, initialData]);

    // Cleanup blob preview URL when it changes or unmounts
    useEffect(() => {
        return () => {
            if (imagePreview) URL.revokeObjectURL(imagePreview);
        };
    }, [imagePreview]);

    // Close dropdown when clicking outside
    useEffect(() => {
        const handleClickOutside = (event) => {
            if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
                setIsSupplierDropdownOpen(false);
            }
            if (categoryDropdownRef.current && !categoryDropdownRef.current.contains(event.target)) {
                setIsCategoryDropdownOpen(false);
            }
        };

        if (isSupplierDropdownOpen || isCategoryDropdownOpen) {
            document.addEventListener('mousedown', handleClickOutside);
        }
        return () => {
            document.removeEventListener('mousedown', handleClickOutside);
        };
    }, [isSupplierDropdownOpen, isCategoryDropdownOpen]);

    // Auto-calculate Price based on Margin
    const applyMarginToPrice = (cost, margin) => {
        const c = parseFloat(cost) || 0;
        const m = parseFloat(margin) || 0;
        const newPrice = c * (1 + (m / 100));
        setFormData(prev => ({ ...prev, price: parseFloat(newPrice.toFixed(2)), cost_price: c }));
    };

    // Auto-calculate Margin based on Price
    const applyPriceToMargin = (price, cost) => {
        const p = parseFloat(price) || 0;
        const c = parseFloat(cost) || 0;
        if (c > 0) {
            const m = ((p - c) / c) * 100;
            setMarginPercent(m.toFixed(1));
        }
        setFormData(prev => ({ ...prev, price: p, cost_price: c }));
    };

    const handleUomChange = (e) => {
        const newUom = e.target.value;
        const selectedOpt = uomOptions.find(o => o.value === newUom);
        setFormData(prev => ({
            ...prev,
            unit_of_measure: newUom,
            product_type: selectedOpt ? selectedOpt.type : prev.product_type,
            measurement_unit: newUom === 'unit' ? '' : newUom
        }));
    };

    const safeParseFloat = (val) => {
        if (!val) return 0;
        if (typeof val === 'number') return val;
        return parseFloat(val.toString().replace(',', '.'));
    };

    // Logic: Total Cost Abstraction
    // The user input for 'Cost Price' represents the TOTAL COST of the item (e.g., Wheel Cost).
    // The DB stores 'cost_price' as UNIT COST (e.g., Per Kg).
    // This function handles the conversion.

    const handleTotalCostChange = (newTotalCost) => {
        // UI shows Total Cost
        setPackPrice(newTotalCost);

        const totalVal = safeParseFloat(newTotalCost);
        const weightVal = safeParseFloat(formData.measurement_value);

        if (totalVal > 0 && weightVal > 0) {
            const newUnitCost = totalVal / weightVal;
            const newUnitCostFixed = parseFloat(newUnitCost.toFixed(2));

            // Recalculate Margin based on existing price
            const currentSalesPrice = safeParseFloat(formData.price);
            if (currentSalesPrice > 0) {
                const newMargin = ((currentSalesPrice - newUnitCostFixed) / newUnitCostFixed) * 100;
                setMarginPercent(newMargin.toFixed(1));
            }

            // Update Unit Cost in FormData
            setFormData(prev => ({ ...prev, cost_price: newUnitCostFixed }));
        }
    };

    const handleWeightChange = (newWeight) => {
        setFormData(prev => ({ ...prev, measurement_value: newWeight }));

        // If Weight changes, Total Cost stays fixed (User's rule), so Unit Cost changes.
        // Total Cost is 'packPrice' state.
        const totalVal = safeParseFloat(packPrice);
        const weightVal = safeParseFloat(newWeight);

        if (totalVal > 0 && weightVal > 0) {
            const newUnitCost = totalVal / weightVal;
            const newUnitCostFixed = parseFloat(newUnitCost.toFixed(2));

            // Recalculate Margin based on existing price
            const currentSalesPrice = safeParseFloat(formData.price);
            if (currentSalesPrice > 0) {
                const newMargin = ((currentSalesPrice - newUnitCostFixed) / newUnitCostFixed) * 100;
                setMarginPercent(newMargin.toFixed(1));
            }

            setFormData(prev => ({ ...prev, cost_price: newUnitCostFixed }));
        }
    };

    // For Unitary items only
    const handleUnitCostChange = (val) => {
        const newCost = safeParseFloat(val);
        applyMarginToPrice(val, marginPercent);
    }

    const toggleSupplier = (id) => {
        setFormData(prev => {
            const current = prev.supplier_ids || [];
            if (current.includes(id)) {
                return { ...prev, supplier_ids: current.filter(sid => sid !== id) };
            } else {
                return { ...prev, supplier_ids: [...current, id] };
            }
        });
    };

    const toggleCategory = (id) => {
        setFormData(prev => {
            const current = prev.category_ids || [];
            if (current.includes(id)) {
                return { ...prev, category_ids: current.filter(cid => cid !== id) };
            } else {
                return { ...prev, category_ids: [...current, id] };
            }
        });
    };

    const getSelectedCategoryNames = () => {
        if (!formData.category_ids || formData.category_ids.length === 0) return t('Select categories...');
        const selected = categories.filter(c => formData.category_ids.includes(c.id));
        if (selected.length === 0) return t('Select categories...');
        if (selected.length <= 2) return selected.map(c => c.name).join(', ');
        return `${selected.length} ${t('categories selected')}`;
    };

    const handleImageSelected = (e) => {
        const file = e.target.files?.[0];
        if (!file) return;
        if (!ALLOWED_IMAGE_MIME.includes(file.type)) {
            showNotification(t('Invalid image format. Use JPEG, PNG or WebP.'), 'error');
            e.target.value = '';
            return;
        }
        if (file.size > MAX_IMAGE_BYTES) {
            showNotification(t('Image too large. Maximum 2 MB.'), 'error');
            e.target.value = '';
            return;
        }
        if (imagePreview) URL.revokeObjectURL(imagePreview);
        setPendingImageFile(file);
        setImagePreview(URL.createObjectURL(file));
        setRemoveExistingImage(false);
        e.target.value = '';
    };

    const handleClearImage = () => {
        if (imagePreview) URL.revokeObjectURL(imagePreview);
        setImagePreview(null);
        setPendingImageFile(null);
        if (serverImageUrl) {
            setRemoveExistingImage(true);
            setServerImageUrl(null);
        }
    };

    // For weighted products: recalculate unit price from cost + margin, update packSalesPrice
    const handleMarginChange = (newMargin) => {
        setMarginPercent(newMargin);
        const m = safeParseFloat(newMargin);
        const unitCost = safeParseFloat(formData.cost_price);
        if (unitCost > 0) {
            const newUnitPrice = unitCost * (1 + (m / 100));
            const newUnitPriceFixed = parseFloat(newUnitPrice.toFixed(2));
            setFormData(prev => ({ ...prev, price: newUnitPriceFixed }));
            const weightVal = safeParseFloat(formData.measurement_value);
            if (weightVal > 0) {
                setPackSalesPrice((newUnitPriceFixed * weightVal).toFixed(2));
            }
        }
    };

    // For weighted products: set packSalesPrice, derive unit price, recalculate margin
    const handleTotalSalesPriceChange = (newTotalSalesPrice) => {
        setPackSalesPrice(newTotalSalesPrice);
        const totalVal = safeParseFloat(newTotalSalesPrice);
        const weightVal = safeParseFloat(formData.measurement_value);
        if (totalVal > 0 && weightVal > 0) {
            const newUnitPrice = totalVal / weightVal;
            const newUnitPriceFixed = parseFloat(newUnitPrice.toFixed(2));
            const unitCost = safeParseFloat(formData.cost_price);
            if (unitCost > 0) {
                const newMargin = ((newUnitPriceFixed - unitCost) / unitCost) * 100;
                setMarginPercent(newMargin.toFixed(1));
            }
            setFormData(prev => ({ ...prev, price: newUnitPriceFixed }));
        }
    };

    const isWeighted = formData.product_type === 'fractional' || formData.product_type === 'pack';

    const getSelectedSupplierNames = () => {
        if (formData.supplier_ids.length === 0) return t('Select suppliers...');
        const selected = suppliers.filter(s => formData.supplier_ids.includes(s.id));
        if (selected.length === 0) return t('Select suppliers...');

        if (selected.length <= 2) {
            return selected.map(s => s.name).join(', ');
        } else {
            return `${selected.length} ${t('suppliers selected')}`;
        }
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setLoading(true);
        try {
            const payload = {
                ...formData,
                measurement_value: formData.measurement_value ? parseFloat(formData.measurement_value) : null
            };

            const saved = initialData
                ? await catalogService.update(initialData.id, payload)
                : await catalogService.create(payload);

            // Image side-effects (after save so we have an id)
            const productId = saved.id;
            if (pendingImageFile) {
                await catalogService.uploadImage(productId, pendingImageFile);
            } else if (removeExistingImage) {
                await catalogService.deleteImage(productId);
            }

            showNotification(
                initialData ? t('Product updated successfully!') : t('Product added successfully!'),
                'success'
            );

            onRefresh();
            onClose();
        } catch (err) {
            const detail = err?.response?.data?.detail;
            const msg = (typeof detail === 'string' && detail)
                || detail?.message
                || err.message
                || t('Error saving product');
            showNotification(msg, 'error');
        } finally {
            setLoading(false);
        }
    };

    return (
        <Drawer
            isOpen={isOpen}
            onClose={onClose}
            title={initialData ? t("Edit Product") : t("Add New Product")}
            size="md"
        >
            <form onSubmit={handleSubmit} className="h-full flex flex-col bg-gray-50/50">
                <div className="flex-1 overflow-y-auto px-4 py-4 space-y-6">

                    {/* SECTION 1: GENERAL INFO */}
                    <div className="bg-white p-4 rounded-xl border border-gray-100 shadow-sm relative z-20">
                        <h4 className="text-sm font-bold text-gray-800 uppercase tracking-wide mb-3 flex items-center gap-2">
                            <Package size={16} className="text-blue-600" /> {t('General Information')}
                        </h4>
                        <div className="space-y-4">
                            {/* Image upload */}
                            <div className="input-group">
                                <label>{t('Product Image')}</label>
                                <div className="flex items-start gap-4">
                                    <div className="w-28 h-28 rounded-lg border-2 border-dashed border-gray-300 bg-gray-50 flex items-center justify-center overflow-hidden flex-shrink-0">
                                        {(imagePreview || serverImageUrl) ? (
                                            <img
                                                src={imagePreview || serverImageUrl}
                                                alt={t('Image preview')}
                                                className="w-full h-full object-cover"
                                            />
                                        ) : (
                                            <div className="text-gray-400 text-xs text-center px-2">
                                                <ImagePlus size={24} className="mx-auto mb-1" />
                                                {t('No image')}
                                            </div>
                                        )}
                                    </div>
                                    <div className="flex-1 flex flex-col gap-2">
                                        <input
                                            ref={fileInputRef}
                                            type="file"
                                            accept="image/jpeg,image/png,image/webp"
                                            className="hidden"
                                            onChange={handleImageSelected}
                                        />
                                        <button
                                            type="button"
                                            onClick={() => fileInputRef.current?.click()}
                                            className="text-sm font-medium text-blue-600 bg-blue-50 hover:bg-blue-100 px-3 py-2 rounded-md flex items-center gap-2 w-fit"
                                        >
                                            <ImagePlus size={16} />
                                            {(imagePreview || serverImageUrl) ? t('Change image') : t('Upload image')}
                                        </button>
                                        {(imagePreview || serverImageUrl) && (
                                            <button
                                                type="button"
                                                onClick={handleClearImage}
                                                className="text-sm font-medium text-red-600 hover:bg-red-50 px-3 py-2 rounded-md flex items-center gap-2 w-fit"
                                            >
                                                <Trash2 size={14} />
                                                {t('Remove image')}
                                            </button>
                                        )}
                                        <p className="text-xs text-gray-400">
                                            {t('JPEG, PNG or WebP. Max 2 MB.')}
                                        </p>
                                    </div>
                                </div>
                            </div>

                            <div className="input-group">
                                <label>{t('Product Name')}</label>
                                <input
                                    type="text"
                                    required
                                    value={formData.name}
                                    onChange={e => setFormData({ ...formData, name: e.target.value })}
                                    placeholder={t("e.g. Queso Barra Danbo")}
                                    className="font-medium"
                                />
                            </div>

                            <div className="grid grid-cols-2 gap-4">
                                <div className="input-group">
                                    <label>{t('SKU / Code')}</label>
                                    <input
                                        type="text"
                                        required
                                        value={formData.sku}
                                        onChange={e => setFormData({ ...formData, sku: e.target.value })}
                                        placeholder={t("e.g. QUESO-001")}
                                    />
                                </div>

                                <div className="input-group relative" ref={categoryDropdownRef}>
                                    <label className="flex items-center gap-1.5"><Tag size={12} className="text-blue-500" /> {t('Categories')}</label>
                                    <div
                                        onClick={() => setIsCategoryDropdownOpen(!isCategoryDropdownOpen)}
                                        className={`w-full bg-white border rounded-lg p-2.5 flex justify-between items-center cursor-pointer transition-all ${isCategoryDropdownOpen ? 'border-blue-500 ring-2 ring-blue-100' : 'border-gray-300 hover:border-gray-400'}`}
                                    >
                                        <span className={`text-sm ${formData.category_ids?.length ? 'text-gray-900 font-medium' : 'text-gray-400'}`}>
                                            {getSelectedCategoryNames()}
                                        </span>
                                        {isCategoryDropdownOpen ? <ChevronUp size={18} className="text-gray-500" /> : <ChevronDown size={18} className="text-gray-500" />}
                                    </div>

                                    {isCategoryDropdownOpen && (
                                        <div className="absolute top-full left-0 right-0 mt-1 bg-white border border-gray-200 rounded-lg shadow-xl z-50 max-h-52 overflow-y-auto">
                                            {categories.length === 0 && <div className="p-4 text-center text-sm text-gray-400 italic">{t('No categories yet. Create one in Catalog → Categories.')}</div>}
                                            {categories.length > 0 && <ul className="divide-y divide-gray-50">
                                                {categories.map(c => {
                                                    const isSelected = (formData.category_ids || []).includes(c.id);
                                                    return (
                                                        <li
                                                            key={c.id}
                                                            onClick={() => toggleCategory(c.id)}
                                                            className={`flex items-center justify-between px-3 py-2.5 cursor-pointer transition-colors ${isSelected ? 'bg-blue-50 text-blue-800' : 'hover:bg-gray-50 text-gray-700'}`}
                                                        >
                                                            <span className={`text-sm ${isSelected ? 'font-bold' : 'font-medium'}`}>{c.name}</span>
                                                            {isSelected && <Check size={16} className="text-blue-600" />}
                                                        </li>
                                                    );
                                                })}
                                            </ul>}
                                        </div>
                                    )}
                                </div>
                            </div>

                            <div className="grid grid-cols-1 gap-4">
                                <div className="input-group relative" ref={dropdownRef}>
                                    <label>{t('Suppliers')}</label>
                                    <div
                                        onClick={() => setIsSupplierDropdownOpen(!isSupplierDropdownOpen)}
                                        className={`w-full bg-white border rounded-lg p-2.5 flex justify-between items-center cursor-pointer transition-all ${isSupplierDropdownOpen ? 'border-blue-500 ring-2 ring-blue-100' : 'border-gray-300 hover:border-gray-400'}`}
                                    >
                                        <span className={`text-sm ${formData.supplier_ids.length ? 'text-gray-900 font-medium' : 'text-gray-400'}`}>
                                            {getSelectedSupplierNames()}
                                        </span>
                                        {isSupplierDropdownOpen ? <ChevronUp size={18} className="text-gray-500" /> : <ChevronDown size={18} className="text-gray-500" />}
                                    </div>

                                    {isSupplierDropdownOpen && (
                                        <div className="absolute top-full left-0 right-0 mt-1 bg-white border border-gray-200 rounded-lg shadow-xl z-50 max-h-52 overflow-y-auto">
                                            {suppliers.length === 0 && <div className="p-4 text-center text-sm text-gray-400 italic">{t('No suppliers found')}</div>}
                                            {suppliers.length > 0 && <ul className="divide-y divide-gray-50">
                                                {suppliers.map(s => {
                                                    const isSelected = formData.supplier_ids.includes(s.id);
                                                    return (
                                                        <li
                                                            key={s.id}
                                                            onClick={() => toggleSupplier(s.id)}
                                                            className={`flex items-center justify-between px-3 py-2.5 cursor-pointer transition-colors ${isSelected ? 'bg-blue-50 text-blue-800' : 'hover:bg-gray-50 text-gray-700'}`}
                                                        >
                                                            <span className={`text-sm ${isSelected ? 'font-bold' : 'font-medium'}`}>{s.name}</span>
                                                            {isSelected && <Check size={16} className="text-blue-600" />}
                                                        </li>
                                                    );
                                                })}
                                            </ul>}
                                        </div>
                                    )}
                                </div>
                            </div>
                        </div>
                    </div>

                    {/* SECTION 2: PRODUCT TYPE & MEASUREMENT */}
                    <div className="bg-white p-4 rounded-xl border border-gray-100 shadow-sm">
                        <h4 className="text-sm font-bold text-gray-800 uppercase tracking-wide mb-3 flex items-center gap-2">
                            <Calculator size={16} className="text-blue-600" /> {t('Product Configuration')}
                        </h4>
                        <div className="space-y-4">
                            <div className="input-group">
                                <label>{t('Product Type')}</label>
                                <div className="flex bg-gray-100 p-1 rounded-lg gap-1">
                                    {[
                                        { id: 'unitary', label: t('Unitary'), icon: Package },
                                        { id: 'fractional', label: t('Fractional'), icon: Calculator },
                                        { id: 'pack', label: t('Pack'), icon: Box }
                                    ].map(type => (
                                        <button
                                            key={type.id}
                                            type="button"
                                            onClick={() => {
                                                const firstValidUom = uomOptions.find(o => o.type === type.id);
                                                setFormData(prev => ({
                                                    ...prev,
                                                    product_type: type.id,
                                                    unit_of_measure: firstValidUom ? firstValidUom.value : prev.unit_of_measure
                                                }));
                                            }}
                                            className={`flex-1 flex items-center justify-center gap-2 py-2 px-3 rounded-md text-sm font-bold transition-all ${formData.product_type === type.id ? 'bg-white text-blue-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
                                        >
                                            <type.icon size={14} />
                                            {type.label}
                                        </button>
                                    ))}
                                </div>
                            </div>

                            <div className="input-group">
                                <label>{t('Sold By (Unit of Measure)')}</label>
                                <select
                                    value={formData.unit_of_measure}
                                    onChange={handleUomChange}
                                    className="bg-gray-50 border-blue-200 font-medium"
                                >
                                    {uomOptions.filter(opt => opt.type === formData.product_type).map(opt => (
                                        <option key={opt.value} value={opt.value}>{opt.label}</option>
                                    ))}
                                </select>
                            </div>
                        </div>
                    </div>

                    {/* SECTION 3: PRICING & PROFIT */}
                    <div className="bg-white p-4 rounded-xl border border-green-100 shadow-sm relative overflow-hidden">
                        <div className="absolute top-0 left-0 w-1 h-full bg-green-500"></div>
                        <h4 className="text-sm font-bold text-gray-800 uppercase tracking-wide mb-3 flex items-center gap-2">
                            <TrendingUp size={16} className="text-green-600" /> {t('Pricing & Profit')}
                        </h4>

                        <div className="space-y-4">
                            <div className="grid grid-cols-2 gap-4">
                                <div className="input-group">
                                    <label>{t('Cost Price')}</label>
                                    <div className="relative">
                                        <span className="absolute left-3 top-2.5 text-gray-400">$</span>
                                        {isWeighted ? (
                                            <input
                                                type="number"
                                                step="0.01"
                                                value={packPrice}
                                                onChange={e => handleTotalCostChange(e.target.value)}
                                                className="pl-7 font-bold text-gray-900"
                                                placeholder="0.00"
                                            />
                                        ) : (
                                            <input
                                                type="number"
                                                step="0.01"
                                                value={formData.cost_price}
                                                onChange={e => handleUnitCostChange(e.target.value)}
                                                className="pl-7 font-bold text-gray-900"
                                                placeholder="0.00"
                                            />
                                        )}
                                    </div>
                                    {isWeighted && formData.cost_price > 0 && (
                                        <div className="text-xs text-blue-600 mt-1">
                                            = ${formData.cost_price} / {formData.unit_of_measure}
                                        </div>
                                    )}
                                </div>
                                <div className="input-group">
                                    <label>{t('Margin (%)')}</label>
                                    <div className="relative">
                                        <span className="absolute right-3 top-2.5 text-gray-400">%</span>
                                        <input
                                            type="number"
                                            step="0.1"
                                            value={marginPercent}
                                            onChange={e => {
                                                if (isWeighted) {
                                                    handleMarginChange(e.target.value);
                                                } else {
                                                    setMarginPercent(e.target.value);
                                                    applyMarginToPrice(formData.cost_price, e.target.value);
                                                }
                                            }}
                                            className="pr-8 font-bold text-emerald-600"
                                            placeholder="30"
                                        />
                                    </div>
                                </div>
                            </div>

                            <div className="input-group">
                                <label className="flex items-center justify-between">
                                    <span>{t('Final Sales Price')} <span className="text-gray-400 font-normal text-xs">/ {formData.unit_of_measure}</span></span>
                                    {isWeighted && <span className="text-xs bg-green-100 text-green-700 px-2 py-0.5 rounded-full font-bold">Auto-Calculated</span>}
                                </label>
                                <div className="flex rounded-md shadow-sm ring-1 ring-inset ring-gray-300 focus-within:ring-2 focus-within:ring-inset focus-within:ring-green-600">
                                    <span className="flex select-none items-center pl-3 pr-2 text-gray-500 font-bold bg-gray-50 rounded-l-md border-r border-gray-200 text-xl">
                                        $
                                    </span>
                                    {isWeighted ? (
                                        <input
                                            type="number"
                                            step="0.01"
                                            required
                                            min="0"
                                            className="block flex-1 border-0 bg-transparent py-3 pl-2 text-green-700 placeholder:text-gray-400 focus:ring-0 sm:text-xl sm:leading-6 font-bold"
                                            value={packSalesPrice}
                                            onChange={e => handleTotalSalesPriceChange(e.target.value)}
                                            placeholder="0.00"
                                        />
                                    ) : (
                                        <input
                                            type="number"
                                            step="0.01"
                                            required
                                            min="0"
                                            className="block flex-1 border-0 bg-transparent py-3 pl-2 text-green-700 placeholder:text-gray-400 focus:ring-0 sm:text-xl sm:leading-6 font-bold"
                                            value={formData.price}
                                            onChange={e => applyPriceToMargin(e.target.value, formData.cost_price)}
                                            placeholder="0.00"
                                        />
                                    )}
                                </div>
                                {isWeighted && formData.price > 0 && (
                                    <div className="text-xs text-green-600 mt-1 text-right font-medium">
                                        = ${formData.price} / {formData.unit_of_measure}
                                    </div>
                                )}
                            </div>

                            {isWeighted && (
                                <div className="bg-blue-50/50 p-3 rounded-lg border border-blue-200 grid grid-cols-2 gap-4">
                                    <div className="col-span-2 text-xs text-blue-600 font-medium flex items-center gap-1">
                                        <Info size={12} /> {t('Enter Pack details to calculate Unit Price automatically')}
                                    </div>
                                    <div className="input-group">
                                        <label className="text-blue-800">
                                            {formData.product_type === 'pack' ? t('Units per Pack') : `${t('Total Weight')} (${formData.unit_of_measure})`}
                                        </label>
                                        <input
                                            type="number"
                                            step="any"
                                            value={formData.measurement_value}
                                            onChange={e => handleWeightChange(e.target.value)}
                                            placeholder={formData.product_type === 'pack' ? "e.g. 6" : "e.g. 8"}
                                            min="0"
                                            className="bg-white border-blue-300 focus:ring-blue-200"
                                        />
                                    </div>
                                    {formData.product_type === 'fractional' && (
                                        <div className="hidden"></div>
                                    )}
                                </div>
                            )}

                            {formData.product_type === 'pack' && formData.measurement_value > 0 && (
                                <p className="text-xs text-gray-500 mt-1 text-right">
                                    ${formData.price} / {formData.measurement_value} {t('units')} = <span className="font-bold text-gray-800">${(parseFloat(formData.price) / parseFloat(formData.measurement_value)).toFixed(2)} / {t('unit')}</span>
                                </p>
                            )}
                        </div>
                    </div>

                    {/* SECTION 4: INVENTORY CONTROLS */}
                    <div className="bg-white p-4 rounded-xl border border-gray-100 shadow-sm">
                        <h4 className="text-sm font-bold text-gray-800 uppercase tracking-wide mb-3 flex items-center gap-2">
                            <Calendar size={16} className="text-orange-500" /> {t('Inventory Tracking')}
                        </h4>

                        <div className="flex flex-col gap-3">
                            <label className="flex items-start gap-3 p-3 rounded-lg border border-gray-200 hover:bg-gray-50 cursor-pointer transition-colors bg-blue-50/30">
                                <input
                                    type="checkbox"
                                    className="mt-1 w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                                    checked={formData.is_inventory_tracked ?? true}
                                    onChange={e => setFormData({ ...formData, is_inventory_tracked: e.target.checked })}
                                />
                                <div>
                                    <span className="block text-sm font-bold text-gray-900">{t('Track Stock Level')}</span>
                                    <span className="text-xs text-gray-500 leading-tight">
                                        {t('Uncheck for services or items sold without inventory limits.')}
                                    </span>
                                </div>
                            </label>

                            {formData.is_inventory_tracked !== false && (
                                <>
                                    <label className="flex items-start gap-3 p-3 rounded-lg border border-gray-200 hover:bg-gray-50 cursor-pointer transition-colors">
                                        <input
                                            type="checkbox"
                                            className="mt-1 w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                                            checked={formData.track_expiry}
                                            onChange={e => setFormData({ ...formData, track_expiry: e.target.checked })}
                                        />
                                        <div>
                                            <span className="block text-sm font-medium text-gray-900">{t('Track Expiry Date')}</span>
                                            <span className="text-xs text-gray-500 leading-tight">
                                                {t('Enables expiry date entry when receiving stock. Useful for perishable goods.')}
                                            </span>
                                        </div>
                                    </label>

                                    <label className="flex items-start gap-3 p-3 rounded-lg border border-gray-200 hover:bg-gray-50 cursor-pointer transition-colors">
                                        <input
                                            type="checkbox"
                                            className="mt-1 w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                                            checked={formData.is_batch_tracked}
                                            onChange={e => setFormData({ ...formData, is_batch_tracked: e.target.checked })}
                                        />
                                        <div>
                                            <span className="block text-sm font-medium text-gray-900">{t('Batch / Lot Tracking')}</span>
                                            <span className="text-xs text-gray-500 leading-tight">
                                                {t('Track Manufacture Dates and Batch Codes for traceability.')}
                                            </span>
                                        </div>
                                    </label>
                                </>
                            )}
                        </div>

                        <div className="mt-4 flex items-start gap-2 text-xs text-amber-600 bg-amber-50 p-2 rounded-md">
                            <AlertCircle size={14} className="shrink-0 mt-0.5" />
                            <p>{t('Note: Actual Expiry and Manufacture dates are entered when you receive stock in the "Inventory" module.')}</p>
                        </div>
                    </div>
                </div>

                <div className="p-4 bg-white border-t border-gray-200 shadow-[0_-4px_6px_-1px_rgba(0,0,0,0.05)] z-10">
                    <button type="submit" className="primary-btn w-full justify-center gap-2 text-lg" disabled={loading}>
                        {loading ? (
                            <span className="animate-pulse">{t('Saving...')}</span>
                        ) : (
                            <>
                                {initialData ? <Save size={20} /> : <PlusCircle size={20} />}
                                {initialData ? t('Update Product') : t('Create Product')}
                            </>
                        )}
                    </button>
                </div>
            </form>
        </Drawer >
    );
};

export default ProductDrawer;
