FROM nginx:alpine

# Copy static files
COPY index.html /usr/share/nginx/html/
COPY stakeholder_dashboard.html /usr/share/nginx/html/

# Copy nginx configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Expose port
EXPOSE 80

# Run nginx
CMD ["nginx", "-g", "daemon off;"]
