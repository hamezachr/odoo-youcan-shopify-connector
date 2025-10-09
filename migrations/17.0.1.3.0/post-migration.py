# -*- coding: utf-8 -*-

def migrate(cr, version):
    """
    Migration script to add image and active fields to ecom.product model
    """
    # Add image and active fields to ecom_product table if they don't exist
    cr.execute("""
        SELECT column_name 
        FROM information_schema.columns 
        WHERE table_name='ecom_product' AND column_name IN ('image', 'image_medium', 'image_small', 'active')
    """)
    existing_columns = [row[0] for row in cr.fetchall()]
    
    if 'image' not in existing_columns:
        cr.execute("ALTER TABLE ecom_product ADD COLUMN image bytea")
    
    if 'image_medium' not in existing_columns:
        cr.execute("ALTER TABLE ecom_product ADD COLUMN image_medium bytea")
    
    if 'image_small' not in existing_columns:
        cr.execute("ALTER TABLE ecom_product ADD COLUMN image_small bytea")
    
    if 'active' not in existing_columns:
        cr.execute("ALTER TABLE ecom_product ADD COLUMN active boolean DEFAULT true")
        cr.execute("UPDATE ecom_product SET active = true WHERE active IS NULL")