# youcan_connector/models/mixin_youcan.py
import time
import requests
import logging
from odoo import models, _

_logger = logging.getLogger(__name__)

TOKEN_URL = "https://api.youcan.shop/oauth/token"
API_ROOT = "https://api.youcan.shop"


class YouCanMixin(models.AbstractModel):
    _name = "youcan.mixin"
    _description = "Mixin d’appel API YouCan"

    # ---------- helpers ----------
    def _headers(self, connector):
        if time.time() >= (connector.expires_at or 0):
            self._refresh_token(connector)
        return {
            "Authorization": f"Bearer {connector.access_token}",
            "Accept": "application/json",
        }

    def _refresh_token(self, connector):
        _logger.info("Refreshing YouCan token")
        resp = requests.post(
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "client_id": connector.client_id,
                "client_secret": connector.client_secret,
                "refresh_token": connector.refresh_token,
            },
            headers={"Accept": "application/json"},
            timeout=30,
        )
        resp.raise_for_status()
        tok = resp.json()
        connector.write(
            {
                "access_token": tok["access_token"],
                "refresh_token": tok["refresh_token"],
                "expires_at": time.time() + tok["expires_in"] - 300,
            }
        )

    # ---------- requêtes ----------
    def youcan_get(self, connector, endpoint, params=None):
        url = f"{API_ROOT}/{endpoint.lstrip('/')}"
        resp = requests.get(url, headers=self._headers(connector), params=params or {})
        resp.raise_for_status()
        return resp.json()
    
    # Removed youcan_post and youcan_delete - use _youcan_api_call instead
    
    def _youcan_api_call(self, method, endpoint, data=None):
        """
        Generic API call method for YouCan (supports GET, POST, DELETE)
        """
        from odoo.exceptions import UserError
        
        if not self.access_token:
            raise UserError(
                f"Le connecteur YouCan '{self.name}' n'est pas autorisé. "
                f"Veuillez cliquer sur 'Autoriser' pour obtenir un token d'accès."
            )
        
        url = f"{API_ROOT}/{endpoint.lstrip('/')}"
        headers = self._headers(self)
        if data:
            headers['Content-Type'] = 'application/json'
        
        try:
            if method.upper() == 'GET':
                resp = requests.get(url, headers=headers, timeout=30)
            elif method.upper() == 'POST':
                resp = requests.post(url, headers=headers, json=data, timeout=30)
            elif method.upper() == 'DELETE':
                resp = requests.delete(url, headers=headers, timeout=30)
            else:
                raise UserError(f"Unsupported HTTP method: {method}")
            
            resp.raise_for_status()
            
            # Return JSON response if available, otherwise return True for successful operations
            try:
                return resp.json()
            except ValueError:
                return True
                
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                raise UserError(
                    f"Erreur d'authentification YouCan (401): Le token d'accès pour le connecteur '{self.name}' "
                    f"est invalide ou expiré. Veuillez re-autoriser le connecteur."
                )
            elif e.response.status_code == 403:
                raise UserError(
                    f"Erreur d'autorisation YouCan (403): Le token d'accès n'a pas les permissions nécessaires "
                    f"pour accéder à '{endpoint}'. Vérifiez les scopes du token."
                )
            elif e.response.status_code == 404:
                raise UserError(
                    f"Erreur YouCan (404): L'endpoint '{endpoint}' n'existe pas. "
                    f"Vérifiez la configuration."
                )
            elif e.response.status_code == 422:
                # Parse validation errors from YouCan
                try:
                    error_data = e.response.json()
                    message = error_data.get('message', 'Validation failed')
                    errors = error_data.get('errors', {})
                    
                    if errors:
                        field_errors = []
                        for field, messages in errors.items():
                            if isinstance(messages, list):
                                field_errors.append(f"{field}: {', '.join(messages)}")
                            else:
                                field_errors.append(f"{field}: {messages}")
                        
                        error_msg = f"{message}\n" + "\n".join(field_errors)
                    else:
                        error_msg = message
                    
                    raise UserError(f"Erreur de validation YouCan (422): {error_msg}")
                except ValueError:
                    # If JSON parsing fails, fall back to generic error
                    raise UserError(f"Erreur de validation YouCan (422): {e.response.text}")
            else:
                raise UserError(
                    f"Erreur YouCan ({e.response.status_code}): {e.response.text}"
                )
        except requests.exceptions.RequestException as e:
            raise UserError(
                f"Erreur de connexion YouCan pour le connecteur '{self.name}': {str(e)}"
            )
    
    def _upload_youcan_media(self, base64_image, filename=None):
        """
        Upload a base64 image to YouCan's media endpoint
        Returns the media URL or ID that can be used in product creation
        """
        import base64
        import io
        from odoo.exceptions import UserError
        from odoo import _
        
        if not base64_image:
            raise UserError(_("Image data is required for upload"))
        
        if not self.access_token:
            raise UserError(
                f"Le connecteur YouCan '{self.name}' n'est pas autorisé. "
                f"Veuillez cliquer sur 'Autoriser' pour obtenir un token d'accès."
            )
        
        try:
            # Decode base64 image
            image_data = base64.b64decode(base64_image)
            
            # Prepare filename
            if not filename:
                filename = "product_image.jpg"
            
            # Prepare multipart form data
            url = f"{API_ROOT}/media"
            headers = self._headers(self)
            # Don't set Content-Type for multipart, requests will set it automatically
            if 'Content-Type' in headers:
                del headers['Content-Type']
            
            files = {
                'file': (filename, io.BytesIO(image_data), 'image/jpeg')
            }
            
            resp = requests.post(url, headers=headers, files=files, timeout=30)
            resp.raise_for_status()
            
            media_response = resp.json()
            
            # Return the media URL or ID based on YouCan's response structure
            # Adjust this based on actual YouCan API response format
            if 'url' in media_response:
                return media_response['url']
            elif 'id' in media_response:
                return media_response['id']
            elif 'data' in media_response and 'url' in media_response['data']:
                return media_response['data']['url']
            else:
                _logger.warning(f"Unexpected media upload response: {media_response}")
                return media_response
                
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                raise UserError(
                    f"Erreur d'authentification YouCan (401): Le token d'accès pour le connecteur '{self.name}' "
                    f"est invalide ou expiré. Veuillez re-autoriser le connecteur."
                )
            elif e.response.status_code == 403:
                raise UserError(
                    f"Erreur d'autorisation YouCan (403): Le token d'accès n'a pas les permissions 'upload-media' "
                    f"nécessaires. Vérifiez les scopes du token."
                )
            elif e.response.status_code == 422:
                # Parse validation errors for media upload
                try:
                    error_data = e.response.json()
                    message = error_data.get('message', 'Media upload validation failed')
                    errors = error_data.get('errors', {})
                    
                    if errors:
                        field_errors = []
                        for field, messages in errors.items():
                            if isinstance(messages, list):
                                field_errors.append(f"{field}: {', '.join(messages)}")
                            else:
                                field_errors.append(f"{field}: {messages}")
                        
                        error_msg = f"{message}\n" + "\n".join(field_errors)
                    else:
                        error_msg = message
                    
                    raise UserError(f"Erreur de validation YouCan media upload (422): {error_msg}")
                except ValueError:
                    raise UserError(f"Erreur de validation YouCan media upload (422): {e.response.text}")
            else:
                raise UserError(
                    f"Erreur YouCan media upload ({e.response.status_code}): {e.response.text}"
                )
        except requests.exceptions.RequestException as e:
            raise UserError(
                f"Erreur de connexion YouCan media upload pour le connecteur '{self.name}': {str(e)}"
            )
        except Exception as e:
            raise UserError(
                f"Erreur lors du décodage de l'image: {str(e)}"
            )
    
    def _youcan_attach_images(self, product_id, urls=None, media_ids=None):
        """
        Attach images to an existing YouCan product using various fallback methods
        
        Args:
            product_id (str): The YouCan product ID
            urls (list): List of public image URLs
            media_ids (list): List of uploaded media IDs
        """
        if not urls:
            urls = []
        if not media_ids:
            media_ids = []
            
        # No-op if both lists are empty
        if not urls and not media_ids:
            _logger.info("No images to attach")
            return
        
        _logger.info(f"Attempting to attach {len(urls)} URLs and {len(media_ids)} media IDs to product {product_id}")
        
        # Track all errors for final reporting
        all_errors = []
        
        # Try different attachment methods in order
        attachment_methods = [
            # Method 1: PATCH with URLs as list of strings
            {
                'method': 'PATCH',
                'endpoint': f'products/{product_id}',
                'data': {'images': urls} if urls else None,
                'description': 'PATCH with URLs as strings'
            },
            # Method 2: PATCH with URLs as list of objects
            {
                'method': 'PATCH', 
                'endpoint': f'products/{product_id}',
                'data': {'images': [{'url': url} for url in urls]} if urls else None,
                'description': 'PATCH with URLs as objects'
            },
            # Method 3: PATCH with media IDs
            {
                'method': 'PATCH',
                'endpoint': f'products/{product_id}',
                'data': {'media_ids': media_ids} if media_ids else None,
                'description': 'PATCH with media IDs'
            },
            # Method 4: POST to images endpoint with URLs
            {
                'method': 'POST',
                'endpoint': f'products/{product_id}/images',
                'data': {'images': urls} if urls else None,
                'description': 'POST to images endpoint with URLs'
            },
            # Method 5: POST to images endpoint with media IDs
            {
                'method': 'POST',
                'endpoint': f'products/{product_id}/images',
                'data': {'media_ids': media_ids} if media_ids else None,
                'description': 'POST to images endpoint with media IDs'
            }
        ]
        
        for method_config in attachment_methods:
            if not method_config['data']:  # Skip if no relevant data for this method
                continue
                
            try:
                _logger.info(f"Trying {method_config['description']}")
                response = self._youcan_api_call(
                    method_config['method'],
                    method_config['endpoint'], 
                    method_config['data']
                )
                
                # Success! Log which method worked and return
                _logger.info(f"Successfully attached images using: {method_config['description']}")
                return response
                
            except UserError as e:
                error_msg = str(e)
                _logger.warning(f"Failed {method_config['description']}: {error_msg}")
                
                # Check if this is a 422 validation error to collect details
                if '422' in error_msg:
                    all_errors.append(f"{method_config['description']}: {error_msg}")
                # For 404/405, just log and continue to next method
                elif any(code in error_msg for code in ['404', '405']):
                    _logger.info(f"Method not supported: {method_config['description']}")
                    continue
                else:
                    # Other errors might be worth collecting
                    all_errors.append(f"{method_config['description']}: {error_msg}")
                    
            except Exception as e:
                error_msg = str(e)
                _logger.warning(f"Unexpected error with {method_config['description']}: {error_msg}")
                all_errors.append(f"{method_config['description']}: {error_msg}")
        
        # If we get here, all methods failed
        if all_errors:
            error_summary = "All image attachment methods failed:\n" + "\n".join(all_errors)
        else:
            error_summary = f"Unable to attach images to product {product_id}: no suitable API method found"
            
        _logger.error(error_summary)
        raise UserError(_(error_summary))
