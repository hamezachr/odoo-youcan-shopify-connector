# -*- coding: utf-8 -*-
import logging

_logger = logging.getLogger(__name__)

def migrate(cr, version):
    """
    Migration script to add missing columns to ecom_product table
    """
    _logger.info("Starting migration for ecommerce_connector v%s", version)
    
    # Check if columns exist and add them if they don't
    columns_to_add = [
        ('image', 'bytea'),
        ('image_medium', 'bytea'), 
        ('image_small', 'bytea'),
        ('active', 'boolean')
    ]
    
    for column_name, column_type in columns_to_add:
        cr.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name='ecom_product' AND column_name=%s
        """, (column_name,))
        
        if not cr.fetchone():
            if column_type == 'boolean':
                cr.execute(f"ALTER TABLE ecom_product ADD COLUMN {column_name} {column_type} DEFAULT true")
            else:
                cr.execute(f"ALTER TABLE ecom_product ADD COLUMN {column_name} {column_type}")
            _logger.info("Added column %s to ecom_product table", column_name)
        else:
            _logger.info("Column %s already exists in ecom_product table", column_name)
    
    _logger.info("Migration completed successfully")